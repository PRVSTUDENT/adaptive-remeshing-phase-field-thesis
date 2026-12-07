# Method C `C5 -> C6` (Package 171) Blocker: Offline Conservation, Donor-Stationarity, and Slit-Tip Continuity Audit

**Audit ID:** `METHOD-C-C5-C6-TRANSFER-CONSERVATION-STATIONARITY-20261207`  
**Priority Directive:** 19 November 2026 Method C Plan (`C5 -> C6` Package 171 re-equilibration blocker)  
**Predecessor Validated Review:** `HND-METHODC-C5-C6-AUDIT-20261207-001` (unsigned UI-transport `APPROVE` at `21972c1e146e6c2eeb3a7c8a1705a528765e3378`, `master_goal_status = OPEN`, zero HPC/package authority; prior `HND-METHODC-TRI-GP-STAGE-AB-20261206-001` `APPROVE`, and `F1636` / `F1639` / `F1640` `REGISTERED_NOT_EXECUTED`)  
**Successor Non-Executable Definition:** [METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md) & [method_c_f1640_fixed_load_test_definition.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_f1640_fixed_load_test_definition.json) (`PLANNED`, `0` executable decks/PBS packages)  
**Machine-Readable Audit:** [c5_c6_transfer_conservation_and_stationarity_audit.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/c5_c6_transfer_conservation_and_stationarity_audit.json)  
**Audit Script:** [audit_c5_c6_transfer_conservation_and_stationarity.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/audit_c5_c6_transfer_conservation_and_stationarity.py)  
**Unit Test Suite:** [test_c5_c6_transfer_conservation_and_stationarity.py](file:///D:/Master%20thesis/Adaptive%20remeshing/tests/unit/test_c5_c6_transfer_conservation_and_stationarity.py)

---

## 1. Governance, Calibration, Declared Units, and Guarded Scheduler State

- **Zero New HPC Work / Zero Authorization Claimed:** `0` PBS submissions, `0` executable HPC packages prepared or staged, `0` claims of HPC submission authority.
- **Zero Modifications to Qualified Packages, Shared Engines, or Frozen UELs:** Frozen UEL `f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`) in `171-R12` and `167-R3`, `isoparametric_gp_transfer.py` (`6B421EB1...`), `driver_package167_c5_continuation.py` (`D5AA8D73...`), `build_package171_r12.py` (`30A6550E...`), `c5_to_c6_adaptive_integration.py` (`0F202F2D...`), and all pre-existing untracked files remain completely untouched.
- **Verified Model Calibration (from `.inp` `*NODE` and `*UEL PROPERTY` cards):**
  - Domain: `0.10 x 0.10` mm (`area = 0.010` mm^2, out-of-plane thickness `B = 1.0` mm), sharp edge crack along `y = 0.050` mm (`0 <= x <= 0.040` mm).
  - Frozen UEL properties: `l_0 = 0.0075` mm, `G_c = 0.0027` kN/mm, `E = 210.0` kN/mm^2 (`GPa`), `nu = 0.3`, `k = 1.0e-7`.
- **Declared Unit Semantics:**
  - Coordinates / `u` / `l_0`: `mm`; reaction force `RF2`: `kN`; global energies `E_el`, `E_frac`, `E_tot`: `kN*mm` (`= J` under `B = 1.0` mm).
  - **Important Legacy Key Clarification:** Because `E = 210.0` kN/mm^2 (`GPa`), the UEL undegraded driving energy `POS_M = 0.5 * C12_0 * max(0, tr(eps))^2 + C33_0 * (e11^2 + e22^2 + 2*e12^2)` and history `H` are numerically in **`kN/mm^2` (`= GPa = 10^3 MPa`)**, even though legacy repository telemetry/JSON keys (including `driver_package167`, `driver_package171_r12`, `f1631`, and backward-compatible `_MPa` keys in the audit JSON) label those numbers `MPa`.
  - Domain integral `int_Omega H dOmega` is in **`kN`** (`kN/mm^2 * mm^2`, numerically equal to `kN*mm` under `B = 1.0` mm); phase KKT residual `r = K_d d - f_d` is in `kN` (`kN*mm` under `B = 1.0` mm, dimensionless `d`).
- **Guarded Scheduler Observation (2026-12-07 CET via `.agents/scripts/Invoke-GuardedSsh.ps1`):**
  - `qstat -u pr21vyci`: exit `0`, empty output (no active queued/running jobs).
  - `qstat -fx 1425704.mmaster02` (`PK_NORM_C2_RIKS`, Case 2 area-refined RIKS): `job_state = F`, `Exit_status = 0`, `run_count = 1`, `exec_host = mnode014/1`, `resources_used.walltime = 19:21:45`, `resources_used.cput = 19:06:38`, `mtime = Sat Dec 5 10:03:34 2026`. Scheduler completion (`Exit_status = 0`) is recorded as a read-only observation only and is **not** scientific acceptance.
- **Strict Separation of Distinct C5 Donors & Comparators:**
  - `1419269.mmaster02` (`P158-R5`, `C4 -> C5` onto `12,544` elements / `12,821` nodes, `52` seam pairs, `u_y = 0.0018503125442191958` mm; `HPC_JOB_LEDGER.csv:L484` `COMPLETED` Exit `0`, reported `force -1.33%`, `energy +0.16%`, `0` healing; raw `Outer 69` ODB/JSON absent from Git).
  - `1419485.mmaster02` (`P166-R3`, `C4 -> C5` onto `12,996` elements / `13,278` nodes, `53` seam pairs, `u_y = 0.0018603125442191958` mm, **`CP01`**).
  - `1419499.mmaster02` (`P163-R3`, `C5` continuation on `12,996` elements, `u_y = 0.0018653125442191958` mm, **`CP02`**).
  - `1419566.mmaster02` (`P167-R3`, `C5` continuation on `12,996` elements, `u_y = 0.0018703125442191958` mm, **`CP03`**).

---

## 2. Primary Finding 1: `CP03` (`1419566.mmaster02`) Is NOT a Jointly Equilibrated Donor

Verification against `f42_mixed_uel.for` (`CE8D5EDC...`), [driver_package167_c5_continuation.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/state_transfer/driver_package167_c5_continuation.py) (`D5AA8D73...`), and [driver_package146_147_pdas_continuation.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/state_transfer/driver_package146_147_pdas_continuation.py) (`9EDE8336...`) establishes why even the **same-mesh** isoparametric control `1420353.mmaster02` (`173_c5_same_mesh_corrected_control`) failed to converge:

1. **Driver Defect in `1419566.mmaster02` (`P167-R3`):** Line 257 of `driver_package167_c5_continuation.py` copies static `self.package/initial_conditions_solution.inc` (verified `max |inc_167 - h_cp02| = 0.000e+00`, `max |inc_167 - h_cp03| = 7.509e-02` kN/mm^2) into every Abaqus phase subproblem directory (`s1_o1_phase`, `s1_o2_phase`), whereas `driver_package166_r2` (`A8EC8AD1...`) and `driver_package163_r2` (`C1B6E36D...`) wrote dynamic `*Initial Conditions, type=SOLUTION` inline using updated `history`. Meanwhile, `driver_package167_c5_continuation.py:335` evaluated Python `solver.kkt()` on `CP03` history (`u_y = 0.0018703125` mm). Because Abaqus solved `s1_o2_phase` with stale `CP02` history, `d` remained clamped to `CP02` damage (`E_frac = 5.814179e-5` kN*mm unchanged from `CP02`) and falsely reported `delta_d = 0.0` convergence at Outer 2.
2. **Direct C5 Stationarity Audit (UEL Quadrature + PDAS `c = 10^3`, `eps = 10^-6`):**

| C5 Checkpoint (Job ID) | `u_y` [mm] | `E_el` [kN*mm] | `E_frac` [kN*mm] | `int H dOmega` [kN] | PDAS Free Nodes | `kkt_dual` [kN*mm] (`margin vs 1e-9`) | Exact Free Solve `max |Delta d|` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`CP01` (`1419485`, `P166-R3`)** | `0.0018603125` | `1.68141e-4` | `5.64304e-5` | `3.20830e-4` | `0` | `9.929e-10` (`0.71%` below) | **`0.000000e+00`** |
| **`CP02` (`1419499`, `P163-R3`)** | `0.0018653125` | `1.67359e-4` | `5.81418e-5` | `3.28405e-4` | `0` | `9.979e-10` (`0.21%` below) | **`0.000000e+00`** |
| **`CP03` (`1419566`, `P167-R3`)** | `0.0018703125` | `1.68257e-4` | `5.81418e-5` | `3.29420e-4` | **`195`** | **`9.554e-09`** (`exceeds`) | **`5.270584e-04`** *(Node `6610`)* |
| **`CP03` under stale `CP02` `H`** | `0.0018703125` | — | — | — | `0` | `9.979e-10` (`0.21%` below) | `0.000000e+00` *(reproduces false `Outer 2`)* |

- **PDAS Thin Classification Margin & Limitations (`GAP-C5C6-03`):** Under `PDASReEquilibrationSolver` (`c = 10^3` (kN*mm)^-1, `eps = 10^-6`), active classification at `d = d_0` requires `-r_i <= EPS/C = 1.0e-9` kN*mm. `CP01` (`9.9288e-10`) and `CP02` (`9.9794e-10`) sit within **`0.71%`** and **`0.21%`** of `1.0e-9` (`< 1%` classification margin), even though both satisfy the `1.0e-6` KKT tolerance with `>1000x` margin and yield `0.0` exact free-solve `Delta d` (vs `CP03`'s `195` free nodes / `5.270584e-4`). This offline PDAS probe is a fixed-`(d_0, H_0)` linearization; it is sensitive to `(c, eps)` scaling and cannot replace a coupled Abaqus mechanical-phase `u_1` solve.
- **`CP02` `E_el`/`E_frac` Split Reconciliation (`GAP-C5C6-01`):** Committed `results/validation/package163_r3_c5_continuation_acceptance_report.json` (`C5F68CF5...`) reports `E_el = 1.70977e-4`, `E_frac = 5.4524e-5`, `E_tot = 2.25501e-4` kN*mm (`+/-3.618e-6` kN*mm component offset vs UEL quadrature, identical sum). By contrast, three authentic frozen-UEL paths agree within `< 1.6e-6` relative: (a) UEL Q4 quadrature over committed `167_*` ICs (`1.673588e-4` / `5.814179e-5` / `2.255006e-4`), (b) untracked local `1419499/c5_forward_continuation_summary.json` (`1.673589e-4` / `5.814170e-5` / `2.255006e-4`), and (c) committed `CP03` runtime `E_frac = 5.814179e-5` where `d` remained clamped at `CP02`. No committed generator script writes `package163_r3_c5_continuation_acceptance_report.json`; while its `5.4524e-5` equals `Package 169 Reference A` (`C4`, `1419543`) `E_fr = 5.4524172e-5` rounded to 5 significant figures (and `2.25501e-4 - 5.4524e-5 = 1.70977e-4`), its production path cannot be proved from committed data and is classified **`UNRESOLVED`** (never forced to match). The UEL-quadrature split is adopted as the UEL-consistent `CP02` baseline for `F1640`, with the acceptance-report split preserved separately.

3. **Exact Parity with Same-Mesh Control `1420353.mmaster02` (`P173`):** When `1420353` supplied `CP03`'s own `H` to Abaqus on the identical C5 mesh (`max |du| = 0`, `max |dd| = 0`), Abaqus `Outer 1` phase produced `raw_delta_d = 5.270839e-04` at Node `6610` (`(0.041, 0.050)` mm) — matching our exact linear free solve (`5.270584e-04`) to **`2.55e-08`** (`52.7x` above the `1e-5` tolerance), initiating active-set erosion (`13,083 -> 429`) and nonconvergence (`Outer 140`: `Delta d = 1.163e-2`, `Delta H = 108.02` kN/mm^2, `RF2 = 0.13994` kN). By contrast, old element-averaged same-mesh control `1420352` (`P172`) jumped `raw_delta_d = 1.444e-2` at `Outer 1` (`27.4x` larger than `1420353`).

---

## 3. Primary Finding 2: `P171-R12` Conservation, Slit-Tip Closing Shift, `psi(u0) > H0` Classification, and Predeclared-Limit Comparison

1. **History Integral & Fracture Energy Conservation:**
   - `P171-R12` (`CP03 -> C6`, `15,252` CPE4 quads, `15,559` nodes, `61,008` GPs): `int_Omega H_0 dOmega = 3.294098e-4` kN (`-0.00297%` vs `CP03`), `E_frac(d_0) = 5.814286e-5` kN*mm (`+0.00183%` vs `CP03`). Global history-integral loss is **not** the blocker.
2. **Slit-Tip Closing Shift & `Node 7685` Geometry-Specific Options (`GAP-C5C6-05`):**
   - In C5 (`12,996` elements), the last untied slit pair is `(6608, 13278)` at `x = 0.040` mm and the first tied node is `6609` at `x = 0.0405` mm. In C6 (`15,252` elements), the last untied slit pair is `(7684, 15559)` at `x = 0.040` mm, while the first tied node `7685` moves inward to `(0.04025, 0.050)` mm (`0.25` um ahead of `0.040`).
   - Scanning all `15,559` C6 nodes proves `Node 7685` is the **unique** receiver node where containing C5 donors differ (`|Delta u_y| = 3.1206e-4` mm, `|Delta d| = 4.3412e-3`). Because `7685` touches **4** C6 elements (`7499`/`7500` `LOWER`, `7623`/`7624` `UPPER`), it has no self-evident single "same flank." Comparing three reproducible geometry-specific options offline (`CP02 -> C6`, all `UNRESOLVED_FOR_INDEPENDENT_REVIEW`):
     - **Option A (`min(host_eid)` -> `LOWER 6437`, matches `SpatialIndex2D(nx=50)` & historical `P171-R12` CSV):** `E_el +1.1269%`, `E_frac +0.0018%`, `E_tot +0.8368%`, `max psi(u_0) = 230.68` kN/mm^2 (`UPPER 7623` GP 2; `6,689` exceeding GPs under `nx=50` default vs `6,696` under `nx=120` + `Node 7685` override due to `<=4.34e-19` mm / `<=2.22e-16` shared-edge candidate roundoff flipping `245` near-threshold GPs at zero physical impact), `1,301` free nodes (`max |Delta d| = 7.5050e-3` at Node `7562`).
     - **Option B (`max(host_eid)` -> `UPPER 6551`, matches `SpatialIndex2D(nx=120)`):** `E_el +1.1415%`, `E_frac -0.0007%`, `E_tot +0.8470%`, `max psi(u_0) = 259.93` kN/mm^2 (`LOWER 7499` GP 3, `6,696` exceeding GPs), `1,300` free nodes (`max |Delta d| = 7.2504e-3` at Node `7812`).
     - **Option C (`symmetric_mean` of containing donors `{6437, 6551}`):** `E_el +0.6814%`, `E_frac +0.0003%`, `E_tot +0.5058%`, `max psi(u_0) = 87.90` kN/mm^2 (`LOWER 7499` GP 3, `6,700` exceeding GPs), `1,302` free nodes (`max |Delta d| = 7.5521e-3` at Node `7562`); restores `y = 0.050` symmetry and cuts initial `psi_max(u_0)` nearly `3x`, but alters single-host-element nodal mapping.
3. **Classification of `psi(u_0) > H_0` — `INDICATIVE_ONLY_NOT_A_CAUSE` (`t_0` only, `GAP-C5C6-04`):**
   - Initial `psi(u_0) > H_0` exceedance is **indicative only** of local slit-tip `u_0` interpolation / step-size refinement at `t_0`, **not** an established cause of `P171-R12` (`1420429`) nonconvergence:
     - Converged `C4->C5` runs `P158-R5` (`1419269`: `10,017/50,176` = `19.96%` GPs, peak `25.72` vs `4.28` kN/mm^2; local-only `REPORTED_ONLY`) and `P166-R3` `CP01` (`1419485`: `9,878/51,984` = `19.00%` GPs, peak `28.01` vs `4.70` kN/mm^2; reproducible from committed files) had higher exceedance fractions yet converged in `69` iterations.
     - In `1420429` (`P174`, `CP03` donor), `Outer 1` `u_1` immediately relaxed `psi_max` from `231.92` to `28.55` kN/mm^2 (`3,123` GPs).
     - Same-mesh `1420353` (`P173`) had `max(psi(u_0)-H_0) = 2.45e-13` yet still failed (`140` iters `NONCONVERGED`).
   - **Scope Limit (`GAP-C5C6-04`):** Because `1420429` used non-stationary `CP03` and no coupled `CP02 -> C6` `u_1` solve has executed, this `t_0` classification does **not** rule out post-`u_1` slit-tip effects on `C6` from `CP02`.
4. **Authentic `1420429` (`P174`) `Outer 16` Provenance Correction (`GAP-C5C6-02`):**
   - Committed `1420429.mmaster02/live_iteration_telemetry.json` gives `Outer 16` minimum `delta_h = 0.43205431` kN/mm^2 (`delta_u_relaxed = 1.697801e-6` mm, `delta_d = 0.00246782`). The historical `0.4272472` (`4.272472e-1` in `f1630_terminal_evaluation_bridge_report.md` L41/L43; `0.427` in `f1631_early_divergence_forensic_report.md`) lacks any committed telemetry source and is retained only as an unsupported historical figure. All `measured_vs_limits` pass/fail booleans are now computed directly rather than hardcoded.
5. **Comparison of Measured Continuity Against Predeclared Limits (`|Delta RF2| <= 2%` [`P163`/`P171-R12`] / `<= 5%` [`P146`/`P158`], `|Delta E_tot| <= 2%`, `Delta d <= 1e-5`, `Delta u <= 1e-9` mm, `Delta H <= 1e-4` kN/mm^2, `KKT <= 1e-6`):**
   - `P171-R12` initial `t_0` (`CP03 -> C6`): `E_tot +0.8379% <= 2%` (PASS), `int_H -0.00297%`, **FAILS stationarity** (`1,445` free nodes, exact free solve `max |Delta d| = 7.567e-3 >> 1e-5`).
   - `1420429` (`P174` `Outer 1`): `RF2 +0.3635% <= 2%`, `E_tot +0.2706% <= 2%`, **FAILS** `Delta d = 9.428e-3 >> 1e-5`.
   - `1420429` (`P174` `Outer 140`): **NONCONVERGED** (`RF2 = 0.096835` kN = `-46.18%` vs `0.179924` kN `>> 2%`/`5%`, `Delta d = 7.624e-3 >> 1e-5`, `Delta H = 311.39 >> 1e-4`).
   - Same-mesh `1420353` (`P173` `Outer 140`): **NONCONVERGED** (`RF2 = 0.13994` kN = `-22.22%` `>> 2%`/`5%`, `Delta d = 1.163e-2 >> 1e-5`).
   - Offline `CP02 -> C6` initial `t_0`: `E_tot +0.8368%` (Option A) / `+0.8470%` (Option B) / `+0.5058%` (Option C) `<= 2%` (PASS), `int_H -0.0033%`, **already yields `1,301` / `1,300` / `1,302` free nodes with `max |Delta d| = 7.250e-3 .. 7.552e-3 >> 1e-5`**, demonstrating that mesh refinement `(0.50 -> 0.25 um)` releases `(d_0, H_0)` KKT equilibrium even from stationary `CP02`.

---

## 4. Clean-Checkout Status (`task-305`), Original Failure Preservation (`task-208`), and Reproducibility

- **Preserved Original Probe Failure (`task-208`):** Initial inline probe command failed with `KeyError: 'int_h'` at line 42 (`task-208.log`); preserved in historical task logs and superseded by the dedicated script `audit_c5_c6_transfer_conservation_and_stationarity.py`.
- **Interrupted Clean-Checkout Worktree Run (`task-305`) — Reported `INCOMPLETE`:** The temporary detached worktree command (`C:\Users\pruth\AppData\Local\Temp\agy_clean_chk_c5c6` at `adcae8727`, `locked`) was interrupted during `git worktree add` at `64%` (`15202/23579` files; `scripts/` and `tests/` not yet materialized, `0` clean-checkout tests executed there). Per session instructions, `agy_clean_chk_c5c6` is preserved untouched with zero destructive cleanup (`0` `git worktree remove --force`, `0` `Remove-Item -Recurse`).
- **Bounded Reproducibility Without Another Full Worktree Creation:** `audit_c5_c6_transfer_conservation_and_stationarity.py` loads `CP02` from committed `167_c5_package167_r3_c2_2_continuation/{nodal_displacements_initial.csv, nodal_phase_field_initial.csv, initial_conditions_solution.inc}` (verified `0.0` max diff vs untracked `converged_checkpoint_02.json` when present locally), treats the six untracked local-only comparator files (`driver_package166_r2_c5_nonaccumulating_history.py`, `163_*/converged_checkpoint_02.json`, and `158_*/{P158_MECHANICAL_DC.inp, nodal_displacements_initial.csv, nodal_phase_field_initial.csv, initial_conditions_solution.inc}`) as optional `UNTRACKED_LOCAL_ONLY`, and `test_05_clean_checkout_dependencies_tracked_without_worktree` verifies via `git ls-files --error-unmatch` that all required modules, UELs (`CE8D5EDC...`), decks, `CP01`/`CP02` ICs/`CP03`, and forensic JSONs are committed in Git `HEAD` (zero dependency on untracked `GAP-TRI-08`/`GAP-TRI-10` files).
- **Pre-existing `GAP-TRI-08` and `GAP-TRI-10` (Preserved Untouched):** Untouched `test_package171_r12_qualification.py` (`c4_to_c5_spatial_mapping` untracked `BD2E1155...`) and `test_isoparametric_gp_transfer.py` (`155_c5_candidate_mesh/M1_C5_CANDIDATE_MESH.inp` untracked `DB261F26...`) remain documented clean-checkout gaps.

---

## 5. Scientific Limits & Next Exact Reviewable Action

- **Scientific Limits:** (1) Offline `(d_0, H_0)` KKT and initial `u_0` audits cannot replace a coupled Abaqus mechanical relaxation `u_1` solve for `CP02 -> C6` (`F1640 PLANNED / NON-EXECUTABLE`); (2) raw intermediate `1420429` ODBs remain on HPC (`Outer 1` values come from committed `F1631` forensic summary `6C127D52...`; `Outer 16` values come from committed `1420429` `live_iteration_telemetry.json`); (3) raw `Outer 69` terminal ODB/endpoint JSON for comparator `1419269` (`P158-R5`) is not committed in Git (`HPC_JOB_LEDGER.csv:L484` + `Outer 9` audit JSON `CF213543...` only).
- **Next Exact Reviewable Action (per `HND-METHODC-C5-C6-AUDIT-20261207-001`):**
  1. `CP03` (`1419566.mmaster02`) is retired as a stationary C5 donor; the `+5 nm` forward-increment option is **NOT accepted** ahead of fixed-load transfer verification.
  2. Prepare and review the **NON-EXECUTABLE** fixed-load `F1640` test definition (`CP02` `1419499.mmaster02` at `u_y = 0.0018653125442191958` mm onto `C6` `P171-R12`, same load before any load advance, pinned SHAs, reconciled `CP02` split, and reviewable `Node 7685` Options A/B/C) in [METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md), **without** creating executable decks/PBS packages or running/submitting any HPC job (`causal_evidence_status = PLANNED`).
