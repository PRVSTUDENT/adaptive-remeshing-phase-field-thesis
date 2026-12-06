# Method C Offline Audit v2: Corrected Transfer Completeness, Precision Bounds, Active-Mask Irreversibility, `Gc`-Aware Energy Continuity, and Operator Equivalence

- **Audit ID**: `METHOD-C-TRANSFER-IRREVERSIBILITY-ENERGY-OFFLINE-AUDIT-V2-20261206`
- **Task / Goal**: `THESIS-TRANSFER-ENERGY-GAP-FIX-20261206` (`THESIS_TRANSFER_ENERGY_GAP_CLOSURE_V1`)
- **Primary Script**: [`scripts/validation/audit_method_c_transfer_irreversibility_energy.py`](../../scripts/validation/audit_method_c_transfer_irreversibility_energy.py)
- **Versioned Machine Output**: [`results/validation/method_c_transfer_irreversibility_energy_audit_v2.json`](../../results/validation/method_c_transfer_irreversibility_energy_audit_v2.json) (`157,125` bytes)
- **Preserved v1 Output**: [`results/validation/method_c_transfer_irreversibility_energy_audit.json`](../../results/validation/method_c_transfer_irreversibility_energy_audit.json) (`SHA256: 4A7E226D96BF635111FFC1B7100C130F9EC07244479F61963211C551B598951B`) and [`docs/validation/METHOD_C_TRANSFER_IRREVERSIBILITY_ENERGY_AUDIT_REPORT.md`](METHOD_C_TRANSFER_IRREVERSIBILITY_ENERGY_AUDIT_REPORT.md) preserved intact for provenance.
- **Unit & Regression Tests**: [`tests/unit/test_method_c_transfer_irreversibility_energy_audit.py`](../../tests/unit/test_method_c_transfer_irreversibility_energy_audit.py) (`8/8` PASS in `0.83 s`)
- **Execution Mode**: Purely offline (`0` new HPC jobs, `0` physics/UEL edits; frozen `CE8D5EDC...` and extended `D9C47D11...` preserved).

---

## 1. Corrections Addressing Codex Code Review Findings

| # | v1 Defect / Overclaim | v2 Verification & Correction |
| :--- | :--- | :--- |
| **1** | v1 prose called `phase1b` (`C48..C52`) GP history $H$ "strictly monotone" despite JSON reporting `min_delta_h_mpa = -8e-6 MPa`. | Unrounded `min_delta_h_mpa` is `-8.1264e-6` (`C48->C49`), `-7.6294e-6` (`C49->C50`), `-5.9988e-6` (`C50->C51`), and `-6.5844e-6 MPa` (`C51->C52`), with `24,850`–`35,304` GPs `< 0.0` and `0` below `-1e-5 MPa`. v2 sets `strict_monotonicity_claimed = false`, states the measured lower bound `min Delta H >= -8.13e-6 MPa`, and notes consistency with possible JSON/serialization precision limits without claiming strict monotonicity or proving cause. |
| **2** | v1 rounded `H` active MAE/min/max to 6 decimal places (`0.0` / `-0.0`) and only printed `uncontained_gp` to stdout. | v2 retains unrounded `mae_active_mpa` (`3.289e-12` to `2.453e-10 MPa`), `rmse_active_mpa`, `min_delta_h_mpa`, `max_delta_h_mpa`, and `max_abs_delta_h_mpa` (`4.857e-10` to `4.728e-07 MPa`), plus durable `contained_gps_count`, `uncontained_gps_count` (`0`), `unmatched_gps_count` (`0`), `fallback_gps_count` (`0`), `gp_coverage_pct` (`100.0%`), and `max_cdist_gp` (`0.0`). Prose reports agreement below `5e-7 MPa` (`1e-6 MPa` rounding precision), not exact `0.0`. |
| **3** | `compute_excursion_stats` counted negative `diff` over all points (`diff < -thr`) but divided by `n_active` (`prev >= 0.01 or next >= 0.01`). | Inactive points (`< 0.01`) affected v1 numerators in `phase1b` (`13`–`18` nodes at `< -1e-3`, `603`–`695` at `< -1e-4`) and `JOB1..JOB5` element centroids (`8`–`21` at `< -1e-4`, `1` at `< -5e-4`). v2 fixes `count_lt_neg*` and `pct_active_lt_neg*` to use strictly `diff[active_mask]`, shifting `phase1b` `< -1e-3` active percentages from `13.91%–17.54%` to **`13.83%–17.47%`**, while also logging `all_count_lt_neg*` and `inactive_count_lt_neg*`. |
| **4** | `eval_donor_d_and_h_at_points` silently defaulted missing donor `d_nodal` / `h_gp` keys and unmatched queries to `0.0`, and used `bin_size=0.35` + `k=32` `cKDTree` without proving equivalence to production operators. | Added `validate_donor_fields_completeness` (`strict_completeness=True`), `fail_on_unmatched=True`, `center_dist` tie-breaking + full-scan safety fallback in `eval_donor_d_and_h_at_points_with_audit`, and `compare_eval_with_production_operators` (Section 2). |
| **5** | v1 hardcoded `Gc = 0.00228 kN/mm` for all `JOB1..JOB5` transitions and attributed the `-6.7542%` `JOB4->JOB5` `E_frac` drop to Step-1 PDE/gradient relaxation. | Parsing `*UEL PROPERTY` reveals `JOB3` and `JOB4` used `Gc = 0.002700 kN/mm`, whereas `JOB1`, `JOB2`, `CYCLE1_ALT`, and `JOB5` used `Gc = 0.002280 kN/mm` (confirmed in `PK_METHOD_C_CASE3_CYCLE4_REFINED_JOB5_RECEIPT.json`). At `JOB4->JOB5`, `Gc` dropped `-15.56%`, so raw `E_frac` dropped `-6.7542%` while `Gc`-normalized `Gamma = E_frac / Gc` rose `+10.4226%` (`5.8980 -> 6.5128 mm^2`). Any remaining Step-1 PDE/gradient redistribution is treated strictly as an unisolated hypothesis. |
| **6** | v1 labeled `<= 5%` energy bands as gates/acceptance without verifying predeclared thresholds, and indexed Step-1 CSV row `[0]` without checking endpoint/row identity. | Verified no universal supervisor-approved `5%` energy acceptance gate exists (`FINAL_THESIS_TOLERANCE_POLICY.md` lists `<= 1%` pending supervisor review; Case 3 `JOB3..JOB5` receipts used a nominal `5%` `E_frac` check where `JOB5` was `DISCLOSED_PARAMETER_DEVIATION`). Renamed flags to `descriptive_within_5pct_*` and `descriptive_within_1pct_*`, and added Step-1 CSV/DAT row-count (`== 1`), `first == last`, and `StepTime == 1.0` endpoint checks. |

---

## 2. Operator Completeness and Equivalence Audit (`JOB3 -> JOB4` & Synthetic Cases)

All 5 `JOB1..JOB5` donor states and all 5 `phase1b` (`C48..C52`) donor/receiver states passed `validate_donor_fields_completeness` with `0` missing nodal `d`, `0` missing quad GP `H`, `0` missing tri GP `H`, and `0` non-finite/negative values. All `JOB1..JOB5` queries achieved `100.0%` containment (`0` uncontained, `0` unmatched, `0` fallback hits).

Comparing `eval_donor_d_and_h_at_points` (`bin_size=0.35`, direct-bin + `k=32` `cKDTree` + full safety fallback) against the two original production operators (`bin_size=2.5`) on representative `JOB3 -> JOB4` boundary, slit, hole, pin, tip, and triangle subsets (`672` nodes, `1,250` GPs) and synthetic outside-bbox fallback cases establishes:

1. **Vs. `c3_orch.transfer_nodal_fields` (`bin_size=2.5`)**: `max |Delta d| = 6.801e-13` (`0 / 672` points `> 1e-12`). Matches to Newton inversion tolerance.
2. **Vs. `scripts/state_transfer/isoparametric_gp_transfer.py` (`bin_size=2.5`, used for `JOB1..JOB5`)**: `max |Delta H| = 6.180e-11 MPa` (`2 / 1,250` points `> 1e-12`, `0` `> 1e-9`), arising solely from shared-edge tie-break (`cd < 1e-10` early-break vs `center_dist`).
3. **Vs. `c3_orch.transfer_gp_history` (`case3_single_job_orchestrator.py`, used for `phase1b` / `1425070`)**: **`305 / 1,250` GPs differed by up to `0.1280 MPa`** because `c3_orch.transfer_gp_history`:
   - queries `range(1, 4)` (`(eid, 1..3)`) on 1-GP donor triangles where `(eid, 2)` and `(eid, 3)` do not exist and silently default to `0.0`, returning `H1 / 3` instead of `H1`;
   - evaluates receiver triangles inside donor quads via unweighted 4-GP mean instead of bilinear `Mk(xi, eta)`; and
   - retains the `xmin - 1e-5 <= gpx <= xmax + 1e-5` bounding-box filter in its fallback loop, returning `0.0` for points `> 1e-5` outside all donor bboxes (verified in synthetic fallback test at `(1.02, 70.5)` where `eval_donor_d_and_h_at_points` gives `H = 3.3660 MPa` and `c3_orch.transfer_gp_history` gives `0.0`).

---

## 3. Corrected Quantitative Tables (`v2`)

### 3.1 `JOB1..JOB5` Cross-Cycle Step-1 Continuity & Seeded Field Precision

| Transition | $G_c$ (`kN/mm`) | $\Delta \rf_2$ (%) | $\Delta E_{\mathrm{el}}$ (%) | $\Delta E_{\mathrm{frac}}$ (%) | $\Gamma = E_{\mathrm{frac}}/G_c$ ($\mathrm{mm}^2$) | $\Delta \Gamma$ (%) | $\Delta E_{\mathrm{tot}}$ (%) | $\max|\Delta H|$ (`MPa`) | Active $H$ MAE (`MPa`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `JOB1_Step1 -> JOB2` | `0.00228 -> 0.00228` | `-0.3891` | `-0.3875` | `-0.2147` | `0.759179 -> 0.757548` | `-0.2147` | `-0.3845` | `4.857e-10` | `3.395e-12` |
| `JOB1_Step1 -> CYCLE1_ALT` | `0.00228 -> 0.00228` | `-0.3916` | `-0.3900` | `-2.0622` | `0.759179 -> 0.743523` | `-2.0622` | `-0.4189` | `4.857e-10` | `3.289e-12` |
| `JOB2 -> JOB3` | `0.00228 -> 0.00270` | `+0.3754` | `+0.3759` | `+0.9625` | `1.515873 -> 1.292391` | `-14.7428` | `+0.3944` | `4.392e-09` | `8.934e-12` |
| `JOB3 -> JOB4` | `0.00270 -> 0.00270` | `-0.2897` | `-0.2895` | `+0.9251` | `5.094707 -> 5.141841` | `+0.9251` | `-0.1552` | `4.728e-07` | `1.872e-10` |
| `JOB4 -> JOB5` | `0.00270 -> 0.00228` | `-0.9501` | `-0.9502` | `-6.7542` | `5.898046 -> 6.512777` | `+10.4226` | `-1.6783` | `4.669e-07` | `2.453e-10` |

- All five receiver `uel_energy_balance.csv` files and `.dat` RP summaries have `1` Step-1 row at `StepTime = 1.0` (`first == last`).
- On the three **same-$G_c$** transitions (`JOB1 -> JOB2`, `JOB1 -> CYCLE1_ALT`, `JOB3 -> JOB4`), $\Delta E_{\mathrm{frac}} = \Delta \Gamma \in [-2.0622\%, +0.9251\%]$ and $\Delta E_{\mathrm{tot}} \in [-0.4189\%, -0.1552\%]$.

### 3.2 `phase1b` (`C48 -> C52`) Measured GP $H$ Lower Bounds & Active-Mask Nodal $d$ Drops

| Transition | GPs | $\min \Delta H$ (`MPa`) | GPs $< 0$ / $< -10^{-5}$ / $< -10^{-2}$ | Active Nodal $d < -10^{-3}$ (v2 Active Mask vs. v1 All-Pts) | Worst Nodal $\Delta d$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `C48 -> C49` | `89,924` | `-8.1264e-06` | `24,850` / `0` / `0` | `2,661 / 17,895` (**`14.8701%`** vs. v1 `2,674` / `14.9427%`) | `-0.105504` |
| `C49 -> C50` | `97,489` | `-7.6294e-06` | `30,146` / `0` / `0` | `3,462 / 19,820` (**`17.4672%`** vs. v1 `3,476` / `17.5378%`) | `-0.101822` |
| `C50 -> C51` | `101,763` | `-5.9988e-06` | `33,084` / `0` / `0` | `2,877 / 20,808` (**`13.8264%`** vs. v1 `2,895` / `13.9129%`) | `-0.106454` |
| `C51 -> C52` | `103,909` | `-6.5844e-06` | `35,304` / `0` / `0` | `3,397 / 21,313` (**`15.9386%`** vs. v1 `3,410` / `15.9996%`) | `-0.103083` |

---

## 4. Preserved Unresolved Limitations

1. Missing Step-1-Hold ODB snapshots and `uel_energy_balance.csv` for production runs (`1425914`, `1425915`, `1425070`, `1425158`, `phase1b`).
2. Unverified full-field Step-1 reconstructed $\uvec$ equivalence (`*INITIAL CONDITIONS, TYPE=DISPLACEMENT` unsupported on 3-layer UEL).
3. Absence of a unilateral nodal lower bound $d \ge d_{\mathrm{old}}$ across remeshing/unloading (`phase1b` wake $d$ drops to `-0.1065`; `1425070` identical-mesh `C21->C22` / `C22->C60` drops to `-0.0749` / `-0.1814`; Case 4 `C0->C1` Step-1 Hold global $d_{\max}$ drop `-0.0278`).
4. `c3_orch.transfer_gp_history` triangle `range(1, 4)` (`H1/3`) and unweighted quad-mean divergences on `phase1b`/`1425070` (preserved as authentic historical solver-driver behavior).
5. Unresolved Case 3 sixfold peak-force discrepancy (`4.3318 kN` vs. `~0.7 kN` in Pandey & Kumar 2025) and deferred `declarations.tex` / PDF polish.
