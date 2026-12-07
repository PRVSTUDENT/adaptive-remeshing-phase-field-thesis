# Method C Case 3 — Local Validation Report: Stages A–D (`C49 -> C50` GP Transfer, Phase 4A Authentic Nodal `U3` Probe, Unit Verification, & Package 299 R2 Hardening)

**Task ID**: `METHOD-C-CASE3-DEFECT-RESOLUTION-LOCAL-VALIDATION-20261207`  
**Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)  
**Previous Independent Review**: `HND-METHODC-CASE3-P1P3-LOCAL-20261207-001` (`APPROVE` for bounded continuation, commit `eb28fb0aa20750fdaada2e92aa40944d463cd0b6`)  
**Execution Platform**: Local Windows 11 Workstation (`PRUTHVI`), Abaqus 2024 + Intel Fortran `ifx` 2026.0, **1 CPU serial**, sequential execution, **0 new HPC PBS submissions** (`cumulative_pbs_submissions = 113`), **0 HPC SSH connections**.

---

## 1. Execution Budget & Protected-Artifact Compliance

| Resource / Constraint | Limit in `HND-METHODC-CASE3-P1P3-LOCAL-20261207-001` | Executed in This Iteration | Status |
|---|---|---|---|
| New HPC PBS submissions / SSH calls | 0 / 0 | 0 / 0 | PASS |
| Local `C49 -> C50` datachecks / 1-CPU solves | max 2 / max 2 | 2 / 2 (`c50_legacy_gp`, `c50_patched_r2`) | PASS |
| Local Phase 4A probe datachecks / 1-CPU solves | max 1 / max 1 | 1 / 1 (`PK_C3_PHASE4A_KNOWN_VALUE_PROBE`) | PASS |
| Total local datachecks / 1-CPU solves | max 3 / max 3 | 3 / 3 sequential | PASS |
| Edits to frozen UELs (`CE8D5EDC...`, `D9C47D11...`), shared GP engine (`6B421EB1...`), `290`, `296`, `297 R2`, `298 R1`, `171 R12`, Cases 1/2/5 | 0 | 0 | PASS |

Note: All Package 298 R2 hardening improvements and Phase 4A authentic `U3` extraction reside in the new isolated package `models/pandey_kumar_mode1/299_method_c_case3_defect_resolution_r2/`, leaving `297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/` and `298_method_c_case3_defect_resolution_r1/` bitwise untouched.

---

## 2. Stage A — Evidence Gap Closure (Phase 1 `H1-A/H1-B` & Phase 3A `C48 -> C49`)

Published under [`results/validation/evidence_p1p3/`](../../results/validation/evidence_p1p3/evidence_manifest.json) (script [`scripts/validation/publish_case3_p1p3_evidence.py`](../../scripts/validation/publish_case3_p1p3_evidence.py)):

1. **Separate Causal Donor Cutoffs**:
   - **Phase 1 Donor (`C0`)**: `PK_METHOD_C_CASE3_COARSE_JOB1`, `Step-2`, `Increment 12`, `step_time = 1.0`, `actual_terminal_u2 = 0.05611011013388634 mm`, `terminal_rf2 = 4.241979122161865 kN`, `state_json SHA-256 = 9FEC7FA8...`, `uses_future_frames = false`.
   - **Phase 3A Donor (`C48`)**: `PK_METHOD_C_CASE3_CYCLE48`, `Step-2`, `Increment 202`, `LPF = 1.0`, `actual_terminal_u2 = 0.2894 mm`, `terminal_rf2 = 2.311824 kN`, `state_json SHA-256 = D8F51CA3...`, `uses_future_frames = false`.
2. **Datacheck Walltime Reconciliation**:
   - The `~37.5–39.6 s` durations reported in the Phase 1/3A JSONs measure **outer Python/`cmd.exe` wrapper runtime** (including Intel oneAPI `setvars.bat`, Abaqus license checkout, and Python process startup).
   - Internal Abaqus `pre.exe` `JOB TIME SUMMARY` inside the archived `*_DC.dat` files reports **`0.50 s CPU / 1 s wallclock`** (`H1-A`/`H1-B`) and **`1.30 s CPU / 1 s wallclock`** (`C49 Legacy`/`R2`).
3. **Corrected `H1-B` Classification**: Explicitly classified as `FAIL_INCOMPLETE_REQUESTED_ADVANCEMENT` (Abaqus process exit `0`, but `*STATIC` reached cutback floor at `Step-2 Inc 12`, `u2 = 0.05613149 mm` vs requested `0.0661101101 mm`).
4. **Raw Evidence & Deck Audits**: Published paired deck diffs (`phase1_h1a_vs_h1b_diff.txt`: 4 changed lines; `phase3_c49_legacy_vs_r2_diff_summary.json`: `0` non-IC diffs across `160,102` lines, `2,656` IC diffs), `.sta`, `.dat` extracts, `.msg` tails, `dc/*.dat`, `uel_energy_balance.csv`, chronological `U2/RF2` CSVs, spatial damage CSVs, and spatial healing map [`fig_case3_p1p3_spatial_damage_and_healing.png`](../../results/figures/case3_defect_resolution/fig_case3_p1p3_spatial_damage_and_healing.png).
   - Spatial inspection confirms Phase 3A `C49` unconstrained hold healing (`min Delta d = -0.0734`, `n = 11,198` elems `< -1e-4` in R2 vs `12,277` in legacy) occurs predominantly along the fractured wake behind the tip (`(28.6, 68.4) mm`) and in the post-hole re-nucleation zone (`x ~ 47–50 mm`).

---

## 3. Stage B — Worst-Case `phase1b C49 -> C50` GP History Transfer Validation

Executed via [`scripts/validation/run_case3_phase3b_c49_c50_experiments.py`](../../scripts/validation/run_case3_phase3b_c49_c50_experiments.py) using donor `PK_METHOD_C_CASE3_CYCLE49` (`phase1b_wake_preserving_validation`, `phys_inp SHA-256 = ECA0A9E0...`, `state_json SHA-256 = 3BB71EC4...`, `.dat`-validated terminal `Step-2 Inc 14`, `LPF = 1.059`, `u2 = 0.29998805 mm`, `RF2 = 1.619497 kN`; local `.odb` `MISSING_LOCAL_ODB`, matched C49 energy reference taken from reproduced local Stage A `c49_patched_r2`) and receiver `PK_METHOD_C_CASE3_CYCLE50_PHYS.inp` (`042252AF...`, `24,751` elements: `24,246` quads + `505` triangles = `97,489` GPs), with **173,402 total deck lines, `0` non-IC diffs, `2,816` IC diffs**.

### 3.1 Offline `97,489`-GP Attribution (`c50_patched_r2` vs `c50_legacy_gp`)
| Host -> Receiver Family | GP Count | Max `\|H_R2 - H_legacy\|` [`kN/mm^2`] | Max Legacy `H` [`kN/mm^2`] | Max R2 `H` [`kN/mm^2`] |
|---|---:|---:|---:|---:|
| `tri -> tri` | 27 | **67.0334** | 33.5167 | **100.5501** |
| `tri -> quad` | 691 | **62.1948** | 31.0974 | **93.2923** |
| `quad -> tri` | 478 | **40.0670** | 94.0168 | **89.9088** |
| `quad -> quad` | 96,293 | `6.07e-8` | 552.0453 | 552.0453 |
| **Total** | **97,489** | Coverage: **100.0%**, Fallbacks: **0** | — | — |

### 3.2 Coupled `1`-CPU Sequential Abaqus Results (`C50-Legacy-GP` vs `C50-Patched-R2`)
| Metric | Donor / Ref C49 | `C50-Legacy-GP` | `C50-Patched-R2` |
|---|---|---|---|
| Datacheck / Solve (`1` CPU RIKS) | — | PASS (`39.69 s`) / `rc=0` (`123.97 s`, `14` incs) | PASS (`39.78 s`) / `rc=0` (`124.06 s`, `14` incs) |
| Hold `u2` / `RF2` | `0.299988 mm` / `1.619497 kN` | `0.299988 mm` / `1.579673 kN` (`-2.459%`, **PASS** `±5%`) | `0.299988 mm` / `1.577773 kN` (`-2.576%`, **PASS** `±5%`) |
| Hold `E_el` / `E_frac` / `E_tot` diff vs C49* | `0.24298` / `0.32108` / `0.56406 kN*mm` | `-2.483%` / `+1.867%` / `-0.007%` | `-2.601%` / `+2.008%` / `+0.023%` |
| Hold triangle max `H` [`kN/mm^2`] | — | `94.0168` | **`100.5501`** (attenuation eliminated) |
| Hold elem-avg healing (`< -1e-4` / `< -1e-3`) | — | `11,275` / `5,340` (`min Delta d = -0.07811`) | **`9,880` (`-12.4%`)** / `4,575` (`min Delta d = -0.07810`) |
| Terminal RIKS `u2` / `RF2` / `tip_x` | — | `0.310102 mm` / `1.253946 kN` / `58.352 mm` | `0.310093 mm` / `1.253098 kN` / `58.352 mm` |

**Interpretation**: Even at the worst-case `67.03 / 62.19 / 40.07 kN/mm^2` GP history transition, Package 297 R2 removes the triangle-donor `H_1/3` attenuation and reduces element-average hold healing count by `12.4%`, while producing virtually identical global RIKS force-displacement and fracture trajectory (`tip_x = 58.352 mm`). However, substantial element-average healing (`9,880` elements, `min Delta d = -0.0781`, concentrated at `(33.3, 64.6) mm` along the fractured wake) persists because the unconstrained phase subproblem lacks nodal `d >= d_old` irreversibility. Compact raw solver evidence and [`fig_case3_phase3b_c49_c50_comparison.png`](../../results/figures/case3_defect_resolution/fig_case3_phase3b_c49_c50_comparison.png) are published under [`results/validation/evidence_c49_c50/`](../../results/validation/case3_phase3b_c49_c50_gp_comparison.json).

---

## 4. Stage C — Phase 4A Authentic Nodal Phase-Field Probe & Unit Verification

Executed via [`scripts/validation/run_case3_phase4a_nodal_u3_probe.py`](../../scripts/validation/run_case3_phase4a_nodal_u3_probe.py) (`1` datacheck + `1` 1-CPU Abaqus solve on a `[0, 4] x [0, 2] mm` mixed `2`-quad + `4`-triangle patch, `9` physical nodes, frozen UEL `CE8D5EDC...`), plus end-to-end Package 299 extraction check on the `6,835`-element `u3_probe.odb`+`.dat`:

1. **Why ODB `U` Lacks `U3`**: Companion visualizer elements (`CPE4`/`CPE3`) activate only planar DOFs `1, 2` in ODB field output (`U.componentLabels = ('U1', 'U2')`). Global phase-field DOF `3` (`U3`) lives on Phase UELs (`U1`/`U3`) and is cleanly exported per-increment in `.dat` via `*NODE PRINT, FREQ=..., SUMMARY=NO\nU3`.
2. **Abaqus Zero-Field `.dat` Behavior (`Step-1-AllZero`)**: When all `U3 == 0.0`, Abaqus suppresses individual node rows and prints `ALL VALUES IN THIS TABLE ARE ZERO`. Package 299 `parse_node_print_u3_from_dat()` handles this banner cleanly, returning `available=True`, `all_values_zero_table=True`, `u3_raw={nid: 0.0}`, and selecting `DAT_NODE_PRINT_U3` strictly by availability/completeness — fixing Package 298's `max(U3) > 0.0` defect.
3. **Analytical Prescribed Nonuniform Verification (`Step-2-PrescribedNonuniform`)**:
   - For prescribed `d_exact(x, y) = 0.10 + 0.15x + 0.10y` (`[0.10, 0.90]`):
     - `.dat` `NODE PRINT U3` reproduces `d_exact` with **`max |err| = 1.11e-16`**.
     - ODB `SDV1` stores `SV_PHASE_TRIAL(PHYSIDX)` (element centroid average `D_AVG`, identical across all 4 GPs of each quad), so nodal averaging of `SDV1` distorts the gradient with **`max |err| = 0.2000` (`20%`!)** and **`RMS = 0.1320`**.
   - On full `6,835`-element Case 3 mesh (`u3_probe.odb`+`.dat`): Package 299 selects `DAT_NODE_PRINT_U3` for all `6,966` physical nodes and preserves **raw unclamped** `min(U3) = -3.0063478e-5`, `max(U3) = 1.0097944` without silent `[0, 1]` clipping.
4. **Unit Convention Proof (`f42_mixed_uel.for`)**:
   - With `E = 210.0`, `Gc = 0.0027`, `l0 = 0.50`, `eps_yy = 0.005`: analytical `H = 0.5*(lambda + 2*mu)*eps_yy^2 = 0.003533653846 kN/mm^2 (= 3.5336538 MPa)` matches ODB `SDV2_min = 0.00353365391 kN/mm^2`; `0.5 * RF2 * u2 = 0.5 * 1.50374635 kN * 0.01 mm = 0.0075187317 kN*mm` matches `uel_energy_balance.csv` `E_elastic_kNmm = 0.0075187317` to all 9 digits.
   - **Conclusion**: `f42_mixed_uel.for` consistently operates in the **`kN – mm – kN/mm^2 (GPa) – kN*mm (J)`** unit system (`1 kN/mm^2 = 1000 MPa`). Calling `H` "MPa (`kN/mm^2`)" in historical metadata was dimensionally ambiguous; Package 299 explicitly records `kN/mm^2 (GPa; 1 kN/mm^2 = 1000 MPa)`.
   - Raw evidence & [`fig_case3_phase4a_nodal_u3_known_value_probe.png`](../../results/figures/case3_defect_resolution/fig_case3_phase4a_nodal_u3_known_value_probe.png) are archived in [`case3_phase4a_nodal_u3_probe.json`](../../results/validation/case3_phase4a_nodal_u3_probe.json).

---

## 5. Stage D — Package 299 R2 Hardening & Updated Defect-Resolution Matrix

Implemented in [`case3_defect_resolution_r2.py`](../../models/pandey_kumar_mode1/299_method_c_case3_defect_resolution_r2/case3_defect_resolution_r2.py) and tested in [`test_case3_package299_hardening_and_p4a.py`](../../tests/unit/test_case3_package299_hardening_and_p4a.py) (**`14 passed in 7.09 s`** including mandatory file-existence checks with zero silent skips):

| Defect ID | Finding / Scope | Resolution in Package 299 R2 | Campaign Status |
|---|---|---|---|
| P1-HOLD | `C0 -> C1` hardcoded `0.0500 mm` hold defect | Exact terminal `u2=0.0561101101` (`-0.4719%` hold `RF2`) | Hold PASS; **forward STATIC cutback OPEN** |
| `P2-EXTRACT-01..03` | Cache provenance, scalar/`u_nodal`/DAT frame match, 0-converged & duplicate inc `.sta/.dat` edge cases | Enforced hash/frame-provenance validation & fail-closed checks | **RESOLVED (Unit + Replay)**; multi-cycle run OPEN |
| `P2-STOP-01..03` | Large negative `RF2`, post-hole connected ligament (`[46.5, 65.0]`), no stale tip fallback | Signed Mode-I floor + `verify_ligament_connectivity()` + fail-closed tip requirement | **RESOLVED (Unit + Replay)**; coupled loop OPEN |
| `P2-MESH-01` | File SHA vs true discretization change | `compute_canonical_mesh_signature()` distinguishes renumbering from remesh | **RESOLVED (Unit)** |
| P3A/P3B (`C48->C49`, `C49->C50`) | Triangle GP attenuation & R2 host parity | Verified across both transitions (`-8.8%` / `-12.4%` healing elems, `0` fallbacks) | **C48->C49 & C49->C50 VALIDATED** |
| P4A Nodal `U3` & Units | `U3` missing in ODB; `max > 0` check; SDV1 smear; `H` units | `.dat` `*NODE PRINT U3` parser + availability check + `kN-mm-GPa` units + raw unclamped preservation | **P4A RESOLVED**; **P4B coupled comparison OPEN** |
| P5 Irreversibility | Unconstrained `U1/U3` heals along wake (`-0.0781`) | Box-PDAS `d >= d_old` external subproblem / coupled test | **OPEN (Awaiting Phase 4B & independent authorization for Phase 5 coupled runs)** |
| P6–P9 | Cycle 22 rupture, coupled stopping, integrated loop, full regression | Deferred sequentially per review plan | **OPEN** |
