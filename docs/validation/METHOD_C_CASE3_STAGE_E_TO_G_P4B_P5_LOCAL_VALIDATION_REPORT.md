# Method C Case 3 — Stages E, F & G (Package 300 R3, Phase 4B Authentic U3 Control & Phase 5 PDAS) Local Validation Report

**Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)  
**Previous Review Reference:** `HND-METHODC-CASE3-P3B-P4A-LOCAL-20261207-001` (`APPROVE`, bounded Stages E–G execution)  
**Isolated Package:** `models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3` (`R3`)  
**Execution Environment:** Local Windows PC, Abaqus 2024 + Intel Fortran (`ifx`), `1` CPU serial, sequential execution, `0` HPC PBS submissions (`cumulative_pbs_submissions = 113` preserved), `0` SSH connections.

---

## 1. Execution & Governance Summary

| Item | Authorized Ceiling | Actual Executed / Verified | Status |
|---|---|---|---|
| Local Abaqus Datachecks (Stages E–G) | `<= 5` | **`4`** (`3` Stage F + `1` Stage G2) | `PASS` (within budget) |
| Local Abaqus 1-CPU Solves (Stages E–G) | `<= 5` | **`4`** (`3` Stage F + `1` Stage G2) | `PASS` (Stage G3 halted at conditional gate) |
| Frozen UEL `CE8D5EDC...` Modifications | `0` | **`0`** | `PASS` (bitwise identical) |
| Capacity UEL `D9C47D11...` Modifications | `0` | **`0`** | `PASS` (bitwise identical) |
| Shared GP Engine `6B421EB1...` Modifications | `0` | **`0`** | `PASS` (bitwise identical) |
| Legacy `290`, `cost_analysis`, `171 R12`, `296..299`, Cases 1/2/5 | `0` edits | **`0`** edits | `PASS` (unit-test asserted) |
| HPC PBS Submissions / SSH Connections | `0` / `0` | **`0` / `0`** | `PASS` |

---

## 2. Stage A & C Evidence Gap Closure (`EVIDENCE-TIME-01/02`, `EVIDENCE-RAW-01`)

All three evidence findings from `HND-METHODC-CASE3-P3B-P4A-LOCAL-20261207-001` were closed and re-published cleanly:

1. **`EVIDENCE-TIME-01` (Causal Donor Step Time):**
   - `PK_METHOD_C_CASE3_COARSE_JOB1` (`Step-2`, `increment = 12`) explicitly records **`step_time = 0.016855476424098015`** alongside `nominal_step_end_time = 1.0`, removing the `1.0` vs `0.016855` ambiguity.
2. **`EVIDENCE-TIME-02` (Datacheck Timing Reconciliation):**
   - [`results/validation/evidence_p1p3/evidence_manifest.json`](../../results/validation/evidence_p1p3/evidence_manifest.json) now records both outer wrapper walltime (`37.5–39.6 s`, including Intel `ifx` environment + licensing) and internal `pre.exe` (`0.7–2.3 s` CPU) + `standard.exe` check (`0.3–1.4 s` CPU) timings for `h1a`, `h1b`, `c49_legacy_gp`, and `c49_patched_r2`.
3. **`EVIDENCE-RAW-01` (Tracked Plain-Text Raw Artifacts Past `.gitignore`):**
   - Root `.gitignore` ignores `*.sta` and `*.dat`. All published raw artifacts across [`evidence_p1p3`](../../results/validation/evidence_p1p3), [`evidence_c49_c50`](../../results/validation/evidence_c49_c50), [`evidence_phase4a_probe`](../../results/validation/evidence_phase4a_probe), [`evidence_phase4b`](../../results/validation/evidence_phase4b), and [`evidence_phase5_pdas`](../../results/validation/evidence_phase5_pdas) are tracked under `*_sta.txt`, `*_dat.txt` / `*_dat_extract.txt` / `*_dat_tail.txt`, `*_DC_dat.txt`, and `*_uel_energy_balance.csv` so all GitHub raw URLs resolve with HTTP `200`, plus the full `u3_probe` `6,835`-element manifest (`100.0%` `U3` completeness).

---

## 3. Stage E — Package 300 R3 Hardening (`P299-*`)

Implemented in [`models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/case3_defect_resolution_r3.py`](../../models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/case3_defect_resolution_r3.py) (`PACKAGE_MANIFEST.json`, `pdas_phase_field.py`, `smoke_import.py`) closing all 11 Stage D audit findings:

- **`P299-DAT-U3-01..04`:** Multi-table `*NODE PRINT` state-machine header validation (disambiguating `U3` vs `RF3`/`CF3` across tables), strict `ALL VALUES IN THIS TABLE ARE ZERO` scope tied to the requested target step/increment, fail-closed `completeness == 100.0%` + missing-node check, and step/increment table isolation.
- **`P299-CONNECTIVITY-01`:** Replaced x-bin occupancy checks with exact BFS FEM element-adjacency graph traversal (`verify_graph_crack_connectivity`), verified against an alternating-y intact ligament counterexample (`P299-CONNECTIVITY-01` regression test).
- **`P299-STOP-02..03`:** Fail-closed non-finite `terminal_rf2`, missing `peak_rf2`, and monotonically non-increasing `peak_rf2` (`max(peak_rf2, ...)`) + explicit reused-mesh / non-progress checks.
- **`P299-TRANSFER-01`, `P299-UNITS-01`, `P299-MESH-01`, `P299-CACHE-01`:** Qualified transfer requires `DAT_NODE_PRINT_U3`/`ODB_U3` unless explicitly opted in for negative-control diagnostics; unit metadata uses `kN`, `mm`, `kN/mm2`, `kN*mm`; canonical permutation-invariant mesh signatures distinguish identical meshes from node/element relabeling; `sys.dont_write_bytecode = True` prevents `.pyc` pollution.

---

## 4. Stage F — Phase 4B Controlled Authentic Nodal `U3` vs `SDV1` (`C49_AUTH -> C50`)

Script: [`scripts/validation/run_case3_stage_f_phase4b.py`](../../scripts/validation/run_case3_stage_f_phase4b.py)  
JSON Audit: [`results/validation/case3_phase4b_u3_vs_sdv1_comparison.json`](../../results/validation/case3_phase4b_u3_vs_sdv1_comparison.json)  
Figure: [`results/figures/case3_defect_resolution/fig_case3_phase4b_authentic_u3_vs_sdv1.png`](../../results/figures/case3_defect_resolution/fig_case3_phase4b_authentic_u3_vs_sdv1.png)

### 4.1 `C49_AUTH` Donor Quantization & Reconstruction Error (`22,863` nodes, `100.0%` completeness)
- **Authentic `.dat` `U3`:** `min = -0.0043962796` (`13` undershoot nodes `< 0`), `max = 1.030556` (`483` overshoot nodes `> 1`).
- **Terminal state (`Step-2-Advance`, inc `14`):** `u2 = 0.299988 mm`, `RF2 = 1.619945 kN`, `E_elas = 0.242976 kN*mm`, `E_frac = 0.321082 kN*mm`, `E_tot = 0.564057 kN*mm`.
- **`SDV1` element-average reconstruction error (`SDV1_avg - U3`):** **`max |err| = 0.209461`**, `RMS = 0.011281`, area-weighted `L2 = 0.013893`.
- **Deck isolation (`C50`):** `173,406` lines total, **`0` non-IC diffs**, `49,502` IC-only diffs. Pre-hold transferred `U3 - SDV1` on `C50`: `max |diff| = 0.209461`, `RMS = 0.009399`. Unclipped raw pre-hold `U3` transfer onto `C50` spans `[-0.000818, 1.018048]` (`315` nodes `> 1.0`, `10` nodes `< 0.0`).

### 4.2 Converged `C50` Paired Result (Comparison A vs Comparison B)

| Metric | Comp A (`SDV1` Control) | Comp B (`Authentic U3`) | Experimental Proof |
|---|---|---|---|
| Hold `u2` / `RF2` | `0.299988 mm` / `1.578240 kN` (`-2.574%`) | `0.299988 mm` / `1.578240 kN` (`-2.574%`) | Identical (`±5%` PASS) |
| Hold `E_elas` / `E_frac` / `E_tot` | `0.236726` / `0.327519` / `0.564246 kN*mm` | `0.236726` / `0.327519` / `0.564246 kN*mm` | `max |U3_B - U3_A| = 0.0` |
| Hold `U3` bounds | `[-0.019705, 1.036658]` (`495 > 1`, `16 < 0`) | `[-0.019705, 1.036658]` (`495 > 1`, `16 < 0`) | Unconstrained UEL solves $K_d(H)d=f_d(H)$ directly |
| True Nodal Hold Healing vs `U3_mapped` | `5,824` nodes (`23.76%` area), `min Δd = -0.063204` | `5,824` nodes (`23.76%` area), `min Δd = -0.063204` | Previously hidden `-0.10378` vs SDV1 exposed |
| Step-2 Terminal (`inc 13`, RIKS) | `u2 = 0.310099 mm`, `RF2 = 1.253430 kN` | `u2 = 0.310099 mm`, `RF2 = 1.253430 kN` | Post-hole tip (`ref_y=52.0`): `(58.419, 51.784) mm` |

**Causal finding from Phase 4B:** `max |U3_B - U3_A| = 0.0` at Hold equilibrium experimentally confirms the source inspection of `f42_mixed_uel.for` (`JTYPE=1/3`): the frozen UEL never reads `d_old` (`SVARS(1..4)`) during equilibrium solves; it solves unconstrained $K_d(H) d = f_d(H)$ from GP history $H$ alone. Therefore improving nodal `d` transfer into `*INITIAL CONDITIONS, TYPE=SOLUTION` without explicit DOF-3 constraints or UEL inequality enforcement cannot stop nodal healing (`5,824` nodes, `min Δd = -0.06320`) or bound violations (`1.03666`).

*(Reporting note: `extract_robust_crack_tip(..., ref_y=None)` returns pre-hole slot `(37.974, 61.598) mm` when the ligament across the hole dominates default y-selection; explicit post-hole tracking `ref_y=52.0` locates the true propagated front advancing from `(53.049, 51.655) mm` on `C49_AUTH` to `(58.419, 51.784) mm` on `C50_B`, i.e., `+5.370 mm` forward propagation past the hole.)*

---

## 5. Stage G1 & G2 — Phase 5 Box-Constrained PDAS Formulation & Coupled Abaqus Probe

Module: [`models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/pdas_phase_field.py`](../../models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/pdas_phase_field.py)  
JSON Audit: [`results/validation/case3_phase5_pdas_coupled_validation.json`](../../results/validation/case3_phase5_pdas_coupled_validation.json)  
Figure: [`results/figures/case3_defect_resolution/fig_case3_phase5_pdas_kkt_and_irreversibility.png`](../../results/figures/case3_defect_resolution/fig_case3_phase5_pdas_kkt_and_irreversibility.png)

### 5.1 Stage G1 — Offline Sparse PDAS Solver Verification (`5/5` tests in `test_case3_package300_hardening_and_pdas.py`)
- Exact global $K_d(H), f_d(H)$ assembly for mixed `Q4` (`2x2` Gauss) and `T3` (`1`-pt centroid) UEL elements matching `f42_mixed_uel.for` to machine precision (`2.59e-10` against Abaqus `RF3`).
- Fail-closed `InfeasibleBoundsError` BEFORE solver launch when $d_{\text{lower}} > d_{\text{upper}}$ (tested on synthetic bounds and verified on raw unprojected `C49_AUTH -> C50`: **`315` violating nodes rejected, max excess `+0.018048`**).
- Exact active-set semismooth-Newton PDAS matches `scipy.optimize.lsq_linear` across all 5 KKT regimes (`d < 0`, `0 < d < 1`, `d > 1`, empty free set, pure-free set) to `< 1e-13`.

### 5.2 Stage G2 — Small Coupled 9-Node Mixed `Q4`/`T3` Abaqus Probe (`PK_C3_PHASE5_G2_PDAS_PROBE`)
1. **Step 1 (`Step-1-PDAS-Hold`) — `100%` Exact KKT Verified Inside Abaqus:**
   - Active sets from offline PDAS: $A_L = \{1, 2, 4\}$, $A_U = \{9\}$, Free $F = \{3, 5, 6, 7, 8\}$.
   - Abaqus converged cleanly (`Exit 0`) with `*BOUNDARY` on $A_L \cup A_U$ and `*NODE PRINT U3, RF3`.
   - Dual / Complementarity verification: Abaqus `RF3` matches exact $K_d(H) U_3 - f_d(H)$ to **`max |err| = 2.591e-10`**:
     - `RF3[A_L] = [+0.002004, +0.003698, +0.001487] > 0` (`min dual = +1.487e-3`)
     - `RF3[A_U] = [-0.003163] < 0` (`min(-RF3) = +3.163e-3`)
     - `RF3[Free] = 0.0` identically across all 5 free nodes.
2. **Step 2 (`Step-2-PDAS-Advance`, `*BOUNDARY, OP=NEW`) — Open-Loop Localization Finding & Gate Decision:**
   - Verified `*BOUNDARY, OP=NEW` genuinely releases formerly active nodes `1` (`0.85 -> 0.9351`, `RF3=0`) and `4` (`0.85 -> 0.9729`, `RF3=0`) while preserving Step-2 mechanical loading (`U2=0.045 mm`).
   - **Open-loop failure:** Predicting Step-2 active sets from uniform-strain $H$ fails under coupled mechanical softening localization: mechanical strain concentrates toward the more-damaged region, dropping actual $H(u)$ in the stiff less-damaged Q4 element so that Node `2` drops from `0.720` to `0.5103` (`min ΔU3 = -0.2097 < 0`) and Node `7` overshoots `1.0049 > 1.0`.
   - **Conditional Gate Honored (`STAGE_G3_DEFERRED_BY_CONDITIONAL_GATE`):** Per Muse's conditional gate rule, `C50` Stage G3 was **not** executed (`4` of `5` solves used; `1` reserved).

### 5.3 Concrete Options for Independent Review & Next Authorization
Because `Step-1-PDAS-Hold` already achieves machine-precision fixed-load KKT irreversibility with the **frozen UEL bitwise unchanged**, whereas continuous multi-increment `Step-2-Advance` strain localization shifts active sets dynamically inside Abaqus increments, we request explicit review/authorization between:
- **Option A (Frozen UEL + Outer Hold-Only PDAS vs Per-Increment Active-Set Rollback Restarts):** Keep frozen `f42_mixed_uel.for` bitwise unchanged; apply exact KKT `*BOUNDARY` PDAS on fixed-load `Step-1-Hold` (solving C50/C6 transfer healing & overshoot at equilibration), and either isolate per-increment PDAS rollback restarts on small static steps or document single-UEL continuous-RIKS active-set constraints as un-enforceable in multi-increment Steps without UEL state support.
- **Option B (Authorized Minimal Versioned UEL v2 in Package 301 ONLY):** Under explicit Muse authorization, create an isolated `301_...` UEL implementing pointwise augmented-Lagrangian / semismooth active-set inequality clamping directly inside the `JTYPE=1/3` Gauss/nodal phase residual (`f42_mixed_uel.for` in `290`, `CE8D5EDC...`, and `D9C47D11...` remain strictly untouched!).

---

## 6. Automated Regression Verification

- **Package 300 R3 Smoke Import:** `py -3 -B models/pandey_kumar_mode1/300_method_c_case3_defect_resolution_r3/smoke_import.py` -> `CASE3_DEFECT_RESOLUTION_300_SMOKE_IMPORT_PASS` (`exit 0`).
- **Pytest Case 3 Defect-Resolution & Hardening Regression (`34 passed in 130.13s`):**
  - `tests/unit/test_case3_phase1_phase2_defect_resolution.py` (`7/7 PASS`)
  - `tests/unit/test_case3_stage_c_c48_c49_tri_gp_package.py` (`7/7 PASS`)
  - `tests/unit/test_case3_stage_c_c48_c49_tri_gp_package_r2.py` (`8/8 PASS`)
  - `tests/unit/test_case3_package299_hardening_and_p4a.py` (`7/7 PASS`)
  - `tests/unit/test_case3_package300_hardening_and_pdas.py` (`5/5 PASS`: protected files unchanged including `298 R1b`/`299 R2`; `P299-DAT-U3-01..04`; `P299-CONNECTIVITY-01` alternating-y counterexample; `P299-MESH-01`/`P299-TRANSFER-01`; Stage G1 all-5-regime KKT parity vs `scipy.optimize.lsq_linear` + fail-closed `InfeasibleBoundsError`)
- **Governance & Bridge Contract Tests (`3/3 suites PASS`):**
  - `tests/unit/test_agy_policy.ps1` (`PASS`)
  - `tests/unit/test_bridge_research_contract.ps1` (`ALL 49 CHECKS PASS`)
  - `tests/unit/test_bridge_thesis_review.ps1` (`ALL THESIS BRIDGE TESTS PASS`)
