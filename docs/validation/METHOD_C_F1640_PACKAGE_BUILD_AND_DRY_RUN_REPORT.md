# Method C `F1640` Offline Package Build, Gap Remediation, and Dry-Run Validation (`CP02 -> C6`)

**Report ID:** `METHOD-C-F1640-PACKAGE-BUILD-AND-DRYRUN-20261207`  
**Task / Goal:** `METHOD-C-F1640-PACKAGE-BUILD-20261207` (`F1640-METHOD-C-CP02-C6-CONTROLLED-EXPERIMENT-QUALIFICATION`) under `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)  
**Predecessor Review:** `HND-METHODC-F1640-DEF-20261207-001` (`APPROVE` on non-executable `F1640` definition at commit `8c3a33eea8cf350e42d1c194e32fad596be2c24f`, `master_goal_status = OPEN`)  
**Target Offline Package:** [models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/PACKAGE_MANIFEST.json)  
**Builder & Dry-Run Script:** [build_f1640_cp02_c6_package.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/build_f1640_cp02_c6_package.py)  
**Machine-Readable Dry-Run Report:** [method_c_f1640_package_dry_run_validation.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_f1640_package_dry_run_validation.json)

---

## 1. Execution Governance & Strict Boundaries

- **Zero Solver / Zero HPC Submissions:** `0` Abaqus solver executions, `0` interactive HPC datacheck runs, `0` `qsub` / PBS submissions, and `0` claims of HPC authorization.
- **Zero Edits to Frozen UEL or Shared Engines:** `f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`) and all shared scripts under `scripts/state_transfer/` remain bitwise unchanged.
- **Causal Evidence Status:** **`PLANNED`** (`t_0` offline transfer integrals and `(d_0, H_0)` KKT diagnostics are measured; coupled `Outer 1..140` Abaqus re-equilibration on `C6` from `CP02` remains unexecuted).

---

## 2. Remediation of `GAP-F1640-01..04` and `GAP-C5C6-07`

### 2.1 `GAP-F1640-01` (`CP02` Outer-235 Provenance)
- Added committed [preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json) (`SHA-256: 151BE6EC3AD7023E8E2AA0E957F61B7C547A16748EC3E41F39B38A96A9EE84CA`) to `audit_c5_c6_transfer_conservation_and_stationarity.py` (`required_paths`, `dep_paths`) and `test_05`/`test_06` (`git ls-files` clean-checkout checks).
- Eliminated bare hardcoded `CP02` `Outer 235` literals (`delta_d = 1.4817222449003964e-06`, `delta_u_mm = 9.892845747238796e-10`, `delta_h_kN_per_mm2 = 9.68011540898317e-05`); all values are loaded dynamically from `preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json` with `outer235_source_artifact` provenance recorded in [method_c_f1640_fixed_load_test_definition.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_f1640_fixed_load_test_definition.json) and [METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md).

### 2.2 `GAP-F1640-02` (`|Delta int_H| < 0.01%` Classification)
- Explicitly qualified `|Delta int_H| < 0.01%` in both [audit_c5_c6_transfer_conservation_and_stationarity.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/audit_c5_c6_transfer_conservation_and_stationarity.py) and [METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_F1640_FIXED_LOAD_TEST_DEFINITION.md) as a **proposed pre-build transfer diagnostic check (NOT an existing predeclared acceptance gate)**, keeping all predeclared `P163`/`P171-R12` thresholds untouched.

### 2.3 `GAP-F1640-03` (`6,689` vs `6,696` Transfer-Pipeline Difference)
- Quantified and documented in `spatial_index_bin_sensitivity_nx50_vs_nx120` within `c5_c6_transfer_conservation_and_stationarity_audit.json`, `method_c_f1640_fixed_load_test_definition.json`, and `METHOD_C_C5_C6_TRANSFER_CONSERVATION_AND_STATIONARITY_REPORT.md`:
  - Shared `SpatialTransferMapper(c5, c6)` (`SpatialIndex2D(nx=50, ny=50)` default, naturally choosing Option A `LOWER 6437` at `Node 7685`) produces **`6,689`** `psi(u_0) > H_0` Gauss points (`max |Delta u| = 4.3368e-19` mm and `max |Delta d| = 2.2204e-16` vs `nx=120 + Node 7685=6437`).
  - `SpatialIndex2D(nx=120, ny=120)` + `Node 7685 = 6437` visits shared-edge candidate elements in a different spatial-bin order, introducing IEEE-754 floating-point roundoff (`|psi - H_0| <= 4.98e-15` kN/mm^2) that flips strict `psi(u_0) > H_0` across `245` near-threshold Gauss points (`net +7`: **`6,689 -> 6,696`**) with identical global integrals and `1,301` free nodes.

### 2.4 `GAP-C5C6-07` Package-Local Driver Remediation & Scientific Implication Review
- Copied `scripts/state_transfer/driver_package171_r12_c6_coupled_pdas.py` (`17C06418...`, untouched) into package-local [driver_f1640_cp02_c6_coupled_pdas.py](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/driver_f1640_cp02_c6_coupled_pdas.py) ONLY, applying two targeted fixes:
  1. **Untracked Import Removal:** Replaced `from scripts.state_transfer.c4_to_c5_spatial_mapping import Mesh2D, QUAD_GP_LOCAL` with committed `from scripts.state_transfer.c3_int_to_c4_spatial_mapping import Mesh2D` (`109B0162...`). `Mesh2D.from_inp` was verified identical across `C5` and `C6`.
  2. **`CP03 -> CP02` Donor Reference & Fail-Closed Load Binding:** Replaced hardcoded `CP03` donor reference globals (`0.17992419` kN / `0.00022639903` kN*mm) and `0.0018703125442191958` mm default load with fail-closed reads from `PACKAGE_MANIFEST.json["donor_source"]` bound to `CP02` (`1419499.mmaster02`, `RF2 = 0.17944329015383154` kN, `E_tot = 0.0002255006134401627` kN*mm, `E_el = 0.00016735882313260867` kN*mm, `E_frac = 5.814179030755405e-05` kN*mm, `u_y = 0.0018653125442191958` mm).
- **Scientific Implication Review:** Updating reference constants to `CP02` ensures `force_discrepancy <= 2%` and `energy_discrepancy <= 2%` evaluate physical continuity relative to the actual `CP02` donor rather than retired `CP03`, while preserving all acceptance tolerances unchanged (`Delta d <= 1e-5`, `Delta u <= 1e-9` mm, `Delta H <= 1e-4` kN/mm^2, `KKT <= 1e-6`, `healing >= -1e-6`, `|Delta RF2| <= 2%`, `|Delta E_tot| <= 2%`). Because `CP02` `E_tot` agrees with `package163_r3_c5_continuation_acceptance_report.json` to `3.9e-10` kN*mm, the `2%` total-energy gate is invariant to the `GAP-C5C6-01` split difference.

---

## 3. Reproducible Choice of Option A & Explicit Differences vs Job `1420429.mmaster02`

- **Node 7685 Choice (`Option A`):** `294_f1640_c6_cp02_held_load_r1` uses unmodified `SpatialTransferMapper(mesh_c5, mesh_c6)` (`nx=50, ny=50`), which deterministically maps `Node 7685` `(0.04025, 0.050)` mm to `LOWER` element `6437` (`u = (-4.44967565e-4, 8.09995713e-4)` mm, `d = 0.64846262`). This is adopted as a **reproducible controlled choice** preserving single-host nodal mapping parity with historical `P171-R12`, **NOT** claimed as proven optimal physics; Options `B` (`UPPER 6551`) and `C` (`symmetric_mean`) remain unexecuted alternatives in [method_c_f1640_fixed_load_test_definition.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_f1640_fixed_load_test_definition.json).
- **Complete Difference Inventory vs `1420429.mmaster02` (`174_c6_r12_picard_baseline`):**
  1. **Donor & Load:** Stationary `CP02` (`1419499.mmaster02`, `0` free nodes, `u_y = 0.0018653125442191958` mm, `0.0` nm load advance) replaces retired non-stationary `CP03` (`1419566.mmaster02`, `195` free nodes, `u_y = 0.0018703125442191958` mm).
  2. **Transferred State & C6 Decks:** `nodal_displacements_initial.csv`, `nodal_phase_field_initial.csv`, `d_lower_bounds.csv`, `active_set_boundary_cards.inc`, `initial_conditions_solution.inc`, and all 5 `.inp` decks (`M1_C6_CP02_HELD_LOAD_R1.inp`, `F1640_MECHANICAL_DC.inp`, `F1640_PHASE_DC.inp`, `F1640_ITER1_MECH.inp`, `F1640_ITER1_PHASE.inp`) reflect `CP02` ICs and `u_y = 0.0018653125442191958` mm.
  3. **Package-Local Driver (`GAP-C5C6-07`) & Naming:** Package-local `driver_f1640_cp02_c6_coupled_pdas.py` (committed `c3_int_to_c4` import, `CP02` refs, `F1640_Step*` / `M1_C6_CP02_R1_*` names) replaces `1420429`'s shared `driver_package171_r12_c6_coupled_pdas.py` (`17C06418...`).
  4. **Package Directory & Runners:** Isolated under `294_f1640_c6_cp02_held_load_r1`, remote dir `/scratch9/pr21vyci/runs/mode1_f1640_c6_cp02_held_load_r1`, with updated `smoke_import.py`, `run_datacheck.sh`, and `submit_M1_C6_CP02_HELD_LOAD_R1.pbs` (explicit `--no-anderson`, `max_outer=140`).
  5. **Unchanged Components:** Frozen UEL `f42_mixed_uel.for` (`CE8D5EDC...`), `isoparametric_gp_transfer.py` (`6B421EB1...`), `driver_package146_147_pdas_continuation.py` (`9EDE8336...`), `anderson_acceleration.py` (`57D004E8...`), `extract_package148_iteration.py` (`4EB4B445...`), C6 15,252-element mesh topology, damped Picard PDAS controls, and all predeclared thresholds remain identical.

---

## 4. Offline Dry-Run, Schema, Unit Test, and Policy Verification Summary

All offline verifications ran after the final build/edit with zero Abaqus or HPC executions:
- **`t_0` Transfer & Conservation:** `15,559 / 15,559` nodes mapped (`0` rejected, `0` slit-flank violations), `d_0 in [0.003390, 0.690981]`, `H_0 in [7.6977e-9, 13.9723]` kN/mm^2, `15,252 / 15,252` (`100.0%`) nonuniform history elements, `E_tot = 2.273876e-4` kN*mm (`+0.8368% <= 2%`), `int_H = 3.283936e-4` kN (`-0.003319%`, within proposed `< 0.01%` diagnostic check), `6,689` exceeding GPs (`nx=50`), `1,301` free nodes (`max |Delta d| = 7.5050e-3`).
- **Deck, Driver & Gate Checks:** Verified LF newlines on all `.inp`/`.inc`/`.sh`/`.pbs` files, `driver.load()`, `driver._deck(...)` synthesis (`F1640_Step1_mechanical` / `F1640_Step1_phase` at `u_y = 0.0018653125442191958` mm), `smoke_import.py` pass, `#PBS -m abe` + `job_notifications.sh` + terminal trap directives, and read-only `scripts/hpc/mode1_execution_gate.validate_manifest(...)` schema pass (`SHA-256 = 42b644b25baa4aacb3e123d9e2527354e817b29a8777e6952036acf37a4ada0a`).
- **Python & Windows Policy Suites (`GAP-F1640-04`):**
  - `py -3 -m pytest tests/unit/test_f1640_cp02_c6_package.py tests/unit/test_c5_c6_transfer_conservation_and_stationarity.py tests/unit/test_method_c_triangle_gp_stage_ab.py tests/unit/test_method_c_transfer_irreversibility_energy_audit.py -q`: **`24 passed in 17.10s`** (exit `0`).
  - `powershell -NoProfile -ExecutionPolicy Bypass -File tests\unit\test_bridge_research_contract.ps1`: **`ALL 49 CHECKS PASS`** (exit `0`).
  - `powershell -NoProfile -ExecutionPolicy Bypass -File tests\unit\test_agy_policy.ps1`: **`PASS`** (exit `0`).
  - `powershell -NoProfile -ExecutionPolicy Bypass -File tests\unit\test_bridge_thesis_review.ps1`: **`ALL THESIS BRIDGE TESTS PASS`** (exit `0`).
  - `py -3 scripts\validation\check_multi_agent_bootstrap.py`: **FAIL (exit `1`)** due to pre-existing v1 bootstrap assertions (`GEMINI.md` `Protocol version: 2`, `README.md`, `ACTIVE_TASK.json` `METHOD-C-NORMAL-BASELINE-RESOLUTION-V1`, active session lock) unrelated to `F1640` package preparation.
