# Case 3 (`1427382`) Substep-3 Extended Newton-Budget Diagnostic

Status: **`OUTCOME_A` (`CONVERGED_DIAGNOSTIC_PENDING_REVIEW`) — Substep 3 converged at 41 accepted Newton corrections (`||r||_inf = 6.779299e-13 < 1e-12`), passing all seven residual checks, irreversibility, history monotonicity, rollback immutability, and both predeclared continuity flags (`max Δd = 0.092475 <= 0.1`, `Δtip = +0.067509 mm <= 0.1 mm`).** Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**; cumulative PBS submissions remain **133** (0 PBS submissions consumed).

---

## 1. Executive Summary & Outcome Classification

Following the independent structured review (`HND-METHODC-CASE3-1427382-SUBSTEP-20261210-001`, decision `APPROVE / DIAGNOSE / OPEN`), exactly one zero-PBS offline diagnostic was executed against the identical third-substep target `U2 = 0.045436140991636376 mm` (`ΔU2 = +0.0001 mm`) starting exclusively from the authenticated accepted substep-2 archive [`continuity_1427382_step_02.npz`](../../results/validation/evidence_stage_n3_1427382_n3_early_r1_solve/continuity_1427382_step_02.npz) (`U2 = 0.045336140991636376 mm`).

- **Reproducibility Gate (Iterations 1–40):** All 40 original Newton iterations were reproduced bit-for-bit (`max_abs_residual_diff = 0.0`, `max_rel_residual_diff = 0.0`, `all_accepted_alpha_matched = true`), including the prolonged `alpha = 1/32` damping plateau (iterations 6–30), recovery through `alpha = 1/16 .. 1/2` (iterations 31–38), and full Newton updates `alpha = 1.0` at iterations 39–40 yielding trial residual `3.0056513909693106e-9`.
- **Extended-Budget Resolution (Correction 41):** One additional full Newton step (`alpha = 1.0`, `||Δx||_inf = 1.1854084929757314e-6`) reduced the coupled infinity-norm residual from `3.0056513909693106e-9` to **`6.779299344117362e-13`** (`< 1e-12`) in **102.54 s** walltime on 1 local CPU.
- **Outcome Classification:** **`OUTCOME_A`** (`CONVERGED_DIAGNOSTIC_PENDING_REVIEW`). The hypothesis that the third substep possessed an accessible equilibrium blocked solely by the 40-correction iteration limit is supported for this increment. Substeps 4 and 5 were **not** executed; the candidate archive is preserved separately and is **not** promoted to a production restart checkpoint.

---

## 2. Provenance & Starting-State Authentication

All input decks, source files, and donor checkpoints were authenticated by SHA-256 and physical equilibrium recomputation prior to advancing `U2`:

| Artifact / Parameter | Verified Value / SHA-256 | Notes |
|---|---|---|
| Starting donor archive (`step_02.npz`) | `02E84E7F858FDCD58388608594F67824A0FFB601BD9DB501002041A42C53C80F` | Preserved untouched in `evidence_stage_n3_1427382_n3_early_r1_solve/` |
| Prior `step_01.npz` (for step-2 residual check) | `0AF0C90ADF18C9A6E213C6EEE509FE8B21ACD10132A82AE236897BE40FD653AB` | Preserved untouched |
| Prior five-substep trace JSON | `037F25393229094709B226800496EAA262DA8764BE8A80A67547D8FF4B8750D7` | Original `FAIL_NEWTON_ITERATION_LIMIT` preserved |
| Receiver mesh & deck (`PK_C3_N3_EARLY_R1_INCR_U.inp`) | `7BEE448A1ED05F0EB39335A7AEE93FFD5A38E5963B71E98296E6561FFCC9CA47` | 11,793 nodes (11,792 phase), 9,638 Q4 + 3,858 T3, 42,410 GPs |
| Frozen `INCR_U` UEL (`f42_mixed_uel_v3_r2_incr_u.for`) | `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696` | Unmodified (`PROPS_MAT = (0.285, 0.00228, 210.0, 0.3, 1e-7)`) |
| Diagnostic script (`diagnose_1427382_substep3_budget.py`) | `5F67EA151531D00ACEFEAE2628D33D5F9DDF09FE3E4A4BE4CDC650B3C15AE7D2` | Separate script, isolated output directory |
| Verified Step-2 `U2` / `RF2` / `tip_x` | `0.045336140991636374 mm` / `3.042129867042863 kN` / `14.43252325 mm` | Recomputed `||r||_inf = 6.664076e-15 < 1e-12` |
| Committed snapshot array digest (before/after) | `5ACE381E4D0A6D49D2C452EFE5B5AB6FFFFFCDA4689E07C4F48BDF1E62E3E2C9` | Byte-identical across all 200 rollback checks |

---

## 3. Newton Replay, Blockwise Residuals & PDAS Diagnostics

| Eval | Accepted Corr. | Coupled `||r||_inf` | Mech `||r_u||_inf` | Phase `||r_d||_inf` | Comp `||phi||_inf` | Accepted `alpha` | Active (`L`/`U`/`F`) | Changes |
|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | 0 | `2.535733e-2` | `2.535733e-2` | `8.698021e-6` | `1.097181e-19` | `1.0` | `1810 / 0 / 9943` | 0 |
| 2 | 1 | `3.193733e-3` | `3.902796e-5` | `1.699321e-5` | `3.193733e-3` | `1.0` | `4091 / 0 / 7662` | 2285 |
| 3 | 2 | `8.935186e-5` | `7.108535e-7` | `2.388178e-9` | `8.935186e-5` | `0.125` | `1865 / 0 / 9888` | 2326 |
| 6 | 5 | `6.258179e-5` | `6.258179e-5` | `1.104556e-6` | `5.985970e-5` | `0.03125` | `1828 / 1 / 9924` | 7 |
| 31 | 30 | `4.899482e-5` | `4.899482e-5` | `9.514780e-7` | `2.706980e-5` | `0.0625` | `1815 / 2 / 9936` | 0 |
| 38 | 37 | `4.120590e-5` | `4.120590e-5` | `9.651335e-7` | `1.200558e-5` | `0.5` | `1817 / 2 / 9934` | 4 |
| 39 | 38 | `3.554863e-5` | `3.554863e-5` | `9.147180e-7` | `6.002789e-6` | `1.0` | `1820 / 2 / 9931` | 19 |
| 40 | 39 | `1.165316e-5` | `1.165316e-5` | `2.913100e-7` | `1.056284e-8` | `1.0` | `1886 / 2 / 9865` | 110 |
| 41 | 40 | `3.005651e-9` | `3.005651e-9` | `1.332742e-10` | `1.074786e-12` | `1.0` | `1815 / 2 / 9936` | 101 |
| **42** | **41** | **`6.779299e-13`** | **`6.779299e-13`** | **`1.915754e-14`** | **`1.734723e-17`** | — | **`1886 / 2 / 9865`** | **101** |

- **Rollback & Immutability Audit:** `200` rollback verification checks across `159` rejected line-search trials; `0` working-state mutations on rejected trials and `0` committed-state mutations.
- **PDAS Evolution (Step 2 -> Candidate):** `fixed = 39 -> 39`, `lower = 1810 -> 1886`, `upper = 0 -> 2`, `free = 9943 -> 9865` (`100` net switching nodes: `87 free_to_lower`, `11 lower_to_free`, `2 free_to_upper`, detailed in [`substep3_budget_1427382_pdas_and_gp_diagnostics.json`](../../results/validation/evidence_stage_n3_1427382_substep3_budget_diag/substep3_budget_1427382_pdas_and_gp_diagnostics.json)).
- **GP History Activation:** `2,609` of `42,410` GPs activated (`2,261` quad + `348` tri), `history_min_change = 0.0`, `history_max_change = 1.6629426251424064`.

---

## 4. Seven-Residual Audit, Irreversibility & Physical Observables

All seven full-geometry checks pass at `U2 = 0.04543614099163638 mm`:

- `max_free_mech_residual_kN = 6.779195260708804e-13`
- `max_dirichlet_rf_residual_kN = 2.525757381022231e-15`
- `rp_coupling_residual_kN = 4.440892098500626e-15`
- `mpc_kinematic_err_mm = 0.0`
- `global_fy_balance_kN = 4.440892098500626e-16`
- `stationarity_inf_kNmm = 1.915735094431409e-14`
- `phi_inf_kNmm = 1.734723475976807e-17`
- **Irreversibility & Bounds:** `min_damage_change = -1.734723475976807e-17` (at node `1005640`, strictly within `-1e-7`), `raw_min_d = 2.823041e-24`, `raw_max_d = 1.0`, `count_d_below_0 = 0`, `count_d_above_1 = 0`.
- **Damage Growth & Front Advancement:** `max_damage_change = 0.09247486037186681` at node `1006263` (`x = 14.251921 mm, y = 69.693995 mm`); connected `d >= 0.5` front advanced from `14.43252325 mm` (`542` elements) to `14.500032175 mm` (`547` elements, `Δtip = +0.067508925 mm`). Both remain below the `0.1` / `0.1 mm` predeclared continuity flags (`jump_flag = false`).
- **Reaction Force:** `RF2 = 3.039035229674233 kN` (`-0.003094637368629805 kN` vs Step 2 `3.042129867042863 kN`), reflecting localized softening accompanying forward damage growth while remaining positive tensile.

---

## 5. Force-Displacement & Energy Accounting (with Qualifications)

| State / Interval | `U2` (mm) | `RF2` (kN) | `E_elas` (kNmm) | `E_frac` (kNmm) | `E_total` (kNmm) | `W_RP` (kNmm) | `ΔE_total` (kNmm) | Defect `W_RP - ΔE_total` (kNmm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hold (Inc 1) | `0.04513614` | `3.03679205` | `0.06853454` | `0.01377404` | `0.08230858` | — | — | — |
| Substep 1 | `0.04523614` | `3.04020884` | `0.06876366` | `0.01385074` | `0.08261439` | `0.00030385` | `0.00030581` | `-1.96095e-6` (`-0.645%` of `W_RP`) |
| Substep 2 | `0.04533614` | `3.04212987` | `0.06895921` | `0.01396231` | `0.08292153` | `0.00030412` | `0.00030713` | `-3.01541e-6` (`-0.992%` of `W_RP`) |
| **Substep 3 (Cand.)** | **`0.04543614`** | **`3.03903523`** | **`0.06904102`** | **`0.01419158`** | **`0.08323260`** | **`0.00030406`** | **`0.00031107`** | **`-7.01391e-6`** (`-2.307%` of `W_RP`, `-2.255%` of `ΔE_tot`) |
| **Cumulative (Hold -> 3)** | `+0.00030000` | `-` | `+0.00050648` | `+0.00041754` | `+0.00092402` | `0.00091203` | `0.00092402` | **`-1.19903e-5`** (`-1.315%` of `W_RP`, `-1.298%` of `ΔE_tot`) |

- **Qualifications:** Trapezoidal `W_RP` assumes RP2 captures all external work channels (unverified independently); GP history uses the same sparse Python implementation as the five-substep solver; constitutive energy consistency, physical path stability/uniqueness, complete independent source authentication of the cluster-side full-precision FIL/snapshot history audit, and original 769-element halo membership remain unresolved.

---

## 6. Deliverables & Verification Summary

- Diagnostic artifacts:
  - [`substep3_budget_1427382_provenance.json`](../../results/validation/evidence_stage_n3_1427382_substep3_budget_diag/substep3_budget_1427382_provenance.json) (`2473BF9B...`)
  - [`substep3_budget_1427382_diagnostic.json`](../../results/validation/evidence_stage_n3_1427382_substep3_budget_diag/substep3_budget_1427382_diagnostic.json) (`475AE740...`)
  - [`substep3_budget_1427382_pdas_and_gp_diagnostics.json`](../../results/validation/evidence_stage_n3_1427382_substep3_budget_diag/substep3_budget_1427382_pdas_and_gp_diagnostics.json) (`65FE305B...`)
  - [`substep3_budget_1427382_candidate.npz`](../../results/validation/evidence_stage_n3_1427382_substep3_budget_diag/substep3_budget_1427382_candidate.npz) (`967D57F8...`)
- Figures (matched-scale damage + convergence/PDAS):
  - [`fig_1427382_substep3_budget_comparison.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substep3_budget_comparison.png) (`AABA811D...`)
  - [`fig_1427382_substep3_budget_state_03.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substep3_budget_state_03.png) (`2E821C5C...`)
  - [`fig_1427382_substep3_budget_convergence_and_pdas.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substep3_budget_convergence_and_pdas.png) (`F26560BA...`)
- Scripts & Tests:
  - [`diagnose_1427382_substep3_budget.py`](../../scripts/validation/diagnose_1427382_substep3_budget.py) (`5F67EA15...`)
  - [`plot_1427382_substep3_budget.py`](../../scripts/validation/plot_1427382_substep3_budget.py) (`E3566001...`)
  - [`test_case3_1427382_substep3_budget_diag.py`](../../tests/unit/test_case3_1427382_substep3_budget_diag.py) (`CE95FDED...`)
- **Next Unresolved Scientific Question:** Whether the remaining displacement substeps 4 (`U2 = 0.04553614 mm`) and 5 (`U2 = 0.04563614 mm`, matching the earlier single-step target) can now be traversed sequentially with an extended Newton budget (e.g. `<= 60` corrections) without triggering continuity flags, and whether the resulting multi-step endpoint lies on the same physical branch as the earlier single-step equilibrium. Awaiting fresh independent scientific review before executing any further target.
