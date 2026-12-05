# Task F1859: Four-Benchmark Reference Comparison & Audited Re-Review Report

**Task ID**: `F1859-FOUR-BENCHMARK-REFERENCE-COMPARISON`  
**Re-Review Goal ID**: `METHOD_A_F1859_REREVIEW_V1` (`HND-METHOD-A-F1859-REREVIEW-001`, superceding unverified claims in prior `HND-F1859-FOUR-BENCHMARK-REFERENCE-COMPARISON-001`)  
**Frozen Subroutine**: `models/pandey_kumar_mode1/f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`)  
**Native Stress Interface**: `models/pandey_kumar_mode1/271_f1830_stress_output_interface/f42_native_miseseri_interface_v1.for` (`E5C98B6F601B1CD586571F8E24F357D15ABBD1C5D5487B52903BA249734279B2`)  
**Method A Adaptive Driver**: `scripts/remeshing/generalized_2d_adaptive_framework_driver_selection_f1852.py` (`42217DAB0B8C3B7EFF9C8BF46FD75B7E99F06E436D9841846DF36C46E618A30A`)  
**Machine-Readable Audit**: `results/validation/f1859_rereview_exit_and_case3_audit.json`  
**Execution Suite Directory**: `models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/`

---

## 1. Audited Executive Summary & Corrections to Prior Claims

This report documents the audited outcomes of the 8-job F1859 Method A (`F1852` one-shot single-remesh) vs. fixed reference mesh comparison across *Pandey & Kumar (2025)* Cases 1, 2, 3, and 5 (`1424420.mmaster02`–`1424427.mmaster02`), correcting false statements in earlier versions of this document:

1. **Verified Terminal Exit Statuses (2/8 Exit 0, 6/8 Exit 1 — Correcting the False `"8/8 Exit 0"` Claim)**:
   - Across the 8 production PBS jobs (`1424420.mmaster02`–`1424427.mmaster02`), **ONLY TWO JOBS EXITED `0` (`COMPLETED`)**:
     - `F1859_REF_C1` (`1424420.mmaster02`, Case 1 Reference) — **Exit `0`**
     - `F1859_J2_C1` (`1424424.mmaster02`, Case 1 Adaptive Job-2) — **Exit `0`**
   - **ALL SIX REMAINING JOBS TERMINATED WITH EXIT `1` (`FAILED`)** due to Abaqus/Standard time-increment cutback exhaustion (`dt_min` limit): `F1859_REF_C2` (`1424421.mmaster02`), `F1859_REF_C3` (`1424422.mmaster02`), `F1859_REF_C5` (`1424423.mmaster02`), `F1859_J2_C2` (`1424425.mmaster02`), `F1859_J2_C3` (`1424426.mmaster02`), and `F1859_J2_C5` (`1424427.mmaster02`).
   - The earlier Section 4 CSV table claiming `"COMPLETED (Exit 0)"` for all 8 jobs was **FALSE** and is replaced by Section 4 below, grounded directly in `project_coordination/HPC_JOB_LEDGER.csv` (lines 673–680) and `results/validation/f1859_four_benchmark_reference_comparison_summary.json`. (Stale `"status": "COMPLETED"` / `"Solver completed Exit 0"` metadata in `models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/f1859_suite_extraction_summary.json` is similarly stale from an intermediate Nov 18 parse and does not override `HPC_JOB_LEDGER.csv`.)
   - **Raw PBS/Abaqus Log Availability**: Raw `.log`, `.sta`, `.msg`, and `.dat` files from `/scratch9/pr21vyci/runs/f1859_suite/` were not committed to the repository and are marked `MISSING (not committed)` as direct file evidence; terminal exit codes are established by the committed ledger and validation JSON, and load-displacement behavior is established directly by the 8 committed `*_rf_u.csv` files.

2. **Correction of the False `">99.8% Load Drop"` Claim (Especially for `F1859_J2_C3`, `REF_C2`, and `REF_C5`)**:
   - The prior text falsely asserted that 5 Exit-1 jobs (`REF_C2`, `REF_C5`, `J2_C2`, `J2_C3`, `J2_C5`) all terminated late after capturing `>99.8%` of load drop. Direct inspection of the committed CSVs proves this claim is **FALSE**:
     - **`F1859_J2_C3` (`1424426.mmaster02`)**: Terminated at `u2 = 0.056000 mm`, `RF2 = 4.311430 kN` (**99.67% of its `4.325905 kN` peak — only `0.3346%` load drop**), `max_damage = 0.670937` (`0.671`). It captured peak load onset and **stalled immediately without softening or reaching severance**.
     - **`F1859_REF_C3` (`1424422.mmaster02`)**: Terminated at `u2 = 0.057678 mm`, `RF2 = 4.131691 kN` (**95.35% of its `4.333346 kN` peak — only `4.6536%` load drop**), `max_damage = 1.000447`. It also stalled immediately after peak without reaching severance.
     - **`F1859_REF_C2` (`1424421.mmaster02`)**: Committed CSV (`PK_F1859_REF_C2_rf_u.csv`) contains only **22 data rows** ending inside elastic/early Step-1 at `u2 = 0.002100 mm`, `RF2 = 0.235186 kN` (`max_damage = 0.048960`, `0.00%` drop), whereas `f1859_suite_extraction_summary.json` records `total_frames = 252`, `peak_load_kn = 0.57168154`, `disp_at_peak_mm = 0.005476`. Post-Step-1 CSV rows for `REF_C2` are **`MISSING` from the committed repository**, so a `>99.8%` load drop is unverified in the committed CSV.
     - **`F1859_REF_C5` (`1424423.mmaster02`)**: Committed CSV (`PK_F1859_REF_C5_rf_u.csv`) contains **294 data rows** ending at `frame 293`, `u2 = 0.007138 mm`, `RF2 = 0.131675 kN` (**18.16% of its `0.724993 kN` peak — `81.84%` load drop**), whereas `f1859_suite_extraction_summary.json` lists `total_frames = 411`. Frames beyond 293 are **`MISSING` from the committed CSV**.
     - Only **`F1859_J2_C2`** (`99.9471%` drop, `RF2 = 0.000316 kN` at `u2 = 0.011703 mm`) and **`F1859_J2_C5`** (`99.8427%` drop, `RF2 = 0.001141 kN` at `u2 = 0.009078 mm`) capture `>99.8%` load drop in their committed Exit-1 CSVs, alongside the two Exit-0 Case 1 runs (`F1859_REF_C1`: `99.9682%` drop; `F1859_J2_C1`: `99.8836%` drop).

3. **Method A Did NOT Solve Case 3 to Severance — Only Method C Reaches Severance on Case 3**:
   - **Method A (`F1859_J2_C3`, `1424426.mmaster02`, 45,009 elements)** failed to solve Case 3 past crack initiation (`u2 = 0.056000 mm`, `RF2 = 4.311430 kN`, `max_damage = 0.670937`). Comparing `F1859_J2_C3` to `F1859_REF_C3` (`4.325905 kN` vs `4.333346 kN`, `0.17%`) establishes only **initial peak-onset load agreement**, **NOT** post-peak propagation, hole interaction, or specimen severance.
   - Across **all committed fixed-mesh Case 3 runs** (`F1859_REF_C3` `1424422` at `u2 = 0.057678 mm`; `F1859_J2_C3` `1424426` at `u2 = 0.056000 mm`; `PK_COST_C3_NORM` `1425065` Exit 1 at 73 increments; `PK_COST_C3_COMB` `1425066` Exit 0 locked at `u2 = 0.058 mm`, `43.65%` load drop; and area-refined normal `PK_COST_EXT_C3_N` `1425098` Exit 1 locked at `u2 = 0.070048 mm`, `RF2 = 4.128885 kN` = `80.41%` of `5.134822 kN` peak), solvers stall in the `u2 = 0.056–0.070 mm` onset/snap-back window without reaching severance.
   - **Only Method C incremental adaptive remeshing reaches severance on Case 3**: Job `1425070.mmaster02` (`PK_COST_EXT_C3_MC`, 60 adaptive cycles, `4,671` -> `26,611` peak elements) traversed the entire specimen to full 2-ligament severance at `u2 = 0.271923 mm` (`0.272 mm`), terminal `RF2 = 0.001695 kN` (`0.039%` of `4.331822 kN` peak, `99.96%` load drop; `results/validation/cost_analysis_extended/case3_method_c_metrics.json`). (This was also independently reproduced on the local workstation across 57 cycles to `u2 = 0.345606 mm`, `RF2 = 0.001694 kN` per `docs/meetings/2026-12-02_SUPERVISOR_MEETING_METHOD_C_CASE3_SUMMARY.md`, and in cluster sensitivity runs `1425369+1425778` to `u2 = 0.275926 mm`, `RF2 = 0.001302 kN`.)

4. **Step 0 Prior Evidence Check (F1828) & PBS Accounting**:
   - `f1859_suite_receipt.json` confirms `step_0_f1828_check`: Task F1828 had no usable Job-2 ODBs (only a Case 1 datacheck).
   - F1859 consumed **16 PBS submissions** (8 preflight-rejected LF-hash runs `1424411.mmaster02`–`1424418.mmaster02` + 8 production runs `1424420.mmaster02`–`1424427.mmaster02`), bringing historical F1859 cumulative PBS submissions to `53` (`HPC_JOB_LEDGER.csv` lines 665–680; `f1859_four_benchmark_reference_comparison_summary.json` lines 10–18). Zero PBS jobs were executed for this audit (`METHOD_A_F1859_REREVIEW_V1`).

---

## 2. Four-Benchmark Component & Solver Audit Matrix (CSV-Verified)

Mesh statistics below come from `results/validation/f1859_four_benchmark_reference_comparison_summary.json`; exit codes come from `project_coordination/HPC_JOB_LEDGER.csv` (lines 673–680); load-displacement values come directly from each committed `*_rf_u.csv` under `models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/`.

| Benchmark | Component / Role | PBS Job ID | Elements | Verified Exit Code (Ledger) | Committed CSV Rows | CSV Peak `(u2 mm, RF2 kN)` | CSV Terminal `(u2 mm, RF2 kN)` | Term / Peak % (Load Drop %) | Max Damage (`CSV` / `ExtJSON`) | CSV Completeness & Audit Finding |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Case 1** | Coarse Job-1 Donor | -- | 4,384 | Exit `0` (prior) | -- | -- | -- | -- | -- | 2,906 F1852 damage pop. (`summary.json`) |
| ($a=0.5$ mm, | Adaptive Mesh (`F1852`) | -- | 20,193 | Directly Verified | -- | -- | -- | -- | -- | Damage Envelope (`d_core=0.5`), 97.30% quads |
| $l_0=0.0075$ mm) | **`F1859_REF_C1`** | `1424420.mmaster02` | 13,960 | **Exit `0` (`COMPLETED`)** | 559 | `(0.005660, 0.734068)` | `(0.010000, 0.000234)` | 0.0318% (`99.97%`) | `1.000804` / `1.0021` | **Complete Exit-0 solve** (wall 7,024 s, PBS 7,083 s) |
| | **`F1859_J2_C1`** | `1424424.mmaster02` | 20,193 | **Exit `0` (`COMPLETED`)** | 505 | `(0.006160, 0.788708)` | `(0.009346, 0.000918)` | 0.1164% (`99.88%`) | `0.0`* / `1.0000` | **Complete Exit-0 solve** (wall 10,738 s, PBS 24,182 s); *CSV `max_damage` col parses `0.0` |
| **Case 2** | Coarse Job-1 Donor | -- | 4,140 | Exit `0` (prior) | -- | -- | -- | -- | -- | 2,906 F1852 damage pop. (`summary.json`) |
| ($a=0.5$ mm, | Adaptive Mesh (`F1852`) | -- | 17,280 | Directly Verified | -- | -- | -- | -- | -- | Damage Envelope (`d_core=0.5`), 97.25% quads |
| $r=0.1$ mm) | **`F1859_REF_C2`** | `1424421.mmaster02` | 23,965 | **Exit `1` (`FAILED`)** | **22** *(incomplete)* | `(0.002100, 0.235186)` in CSV (`0.571682` ExtJSON) | `(0.002100, 0.235186)` in CSV | `100.0%` (`0.0%` in CSV) | `0.048960` / `1.0000` | **Post-peak cutback Exit 1** (wall 14,455 s, PBS 14,495 s); **252-frame tail CSV MISSING from git** |
| | **`F1859_J2_C2`** | `1424425.mmaster02` | 17,280 | **Exit `1` (`FAILED`)** | 557 | `(0.005770, 0.597955)` | `(0.011703, 0.000316)` | 0.0529% (`99.95%`) | `0.0`* / `1.0005` | **Exit 1 at `dt_min`** after `99.95%` softening tail (wall 10,107 s, PBS 10,172 s) |
| **Case 3** | Coarse Job-1 Donor | -- | 6,835 | Exit `0` (prior) | -- | -- | -- | -- | -- | 3,923 F1852 damage pop. (`summary.json`) |
| ($a=10$ mm, | Adaptive Mesh (`F1852`) | -- | 45,009 | Directly Verified | -- | -- | -- | -- | -- | Damage Envelope (`d_core=0.5`), 97.29% quads |
| $l_0=0.285$ mm) | **`F1859_REF_C3`** | `1424422.mmaster02` | 12,110 | **Exit `1` (`FAILED`)** | **72** | `(0.056253, 4.333346)` | `(0.057678, 4.131691)` | **95.35% (`4.65%`)** | **`1.000447` / `1.0004`** | **STALLED AT PEAK ONSET (Exit 1)**, no severance (wall 605 s, PBS 642 s) |
| | **`F1859_J2_C3`** | `1424426.mmaster02` | 45,009 | **Exit `1` (`FAILED`)** | **72** | `(0.055981, 4.325905)` | `(0.056000, 4.311430)` | **99.67% (`0.33%`)** | **`0.670937` / `0.6709`** | **STALLED AT PEAK ONSET (Exit 1)**, **NO severance** (wall 7,214 s, PBS 7,276 s) |
| **Case 5** | Coarse Job-1 Donor | -- | 2,566 | Exit `0` (prior) | -- | -- | -- | -- | -- | 2,566 F1852 damage pop. (`summary.json`) |
| (7 voids, | Adaptive Mesh (`F1852`) | -- | 15,411 | Directly Verified | -- | -- | -- | -- | -- | Native Stress Error (`MISESERI`), 97.74% quads |
| $l_0=0.008$ mm) | **`F1859_REF_C5`** | `1424423.mmaster02` | 15,708 | **Exit `1` (`FAILED`)** | **294** *(partial)* | `(0.005720, 0.724993)` | `(0.007138, 0.131675)` | **18.16% (`81.84%`)** | `0.0`* / `1.0000` | **Exit 1 at `dt_min`** (wall 14,467 s, PBS 14,503 s); **CSV ends at frame 293 (`81.84%` drop), frames 294–411 MISSING** |
| | **`F1859_J2_C5`** | `1424427.mmaster02` | 15,411 | **Exit `1` (`FAILED`)** | 874 | `(0.005720, 0.725083)` | `(0.009078, 0.001141)` | 0.1573% (`99.84%`) | `0.0`* / `1.0000` | **Exit 1 at `dt_min`** after `99.84%` softening tail (wall 22,095 s, PBS 22,169 s) |

\* Note on CSV `max_damage`: For the 4 files parsed by `parse_dat_history.py` (`step='Unknown'`), the `max_damage` column was populated as `0.0` while final-frame ODB `max_damage_global` was recorded separately in `f1859_suite_extraction_summary.json`.

---

## 3. Case 3 Failure of Fixed-Mesh & Method A vs. Method C Severance

Method A (`F1852` one-shot remeshing) constructs a single static adapted mesh from coarse Job-1 (`45,009` elements for `F1859_J2_C3`) and attempts to solve the rest of the fracture trajectory on that frozen mesh. Direct comparison across all committed Case 3 evidence establishes that fixed-mesh and one-shot solves fail to sever the plate, and **only Method C achieves complete severance on Case 3**:

| Case 3 Run / Formulation | PBS Job ID | Elements | Exit Code | Terminal $u_2$ (mm) | Peak $RF_2$ (kN) | Terminal $RF_2$ (kN) | Term / Peak % | Reached Severance? | Committed Evidence Path |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`F1859_J2_C3`** (Method A `F1852` 1-shot) | `1424426.mmaster02` | 45,009 | **1 (FAIL)** | `0.056000` | `4.325905` | `4.311430` | **99.67%** | **NO** (`d_max=0.6709`) | `models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3/PK_F1859_J2_C3_rf_u.csv` |
| **`F1859_REF_C3`** (Fixed literature ref) | `1424422.mmaster02` | 12,110 | **1 (FAIL)** | `0.057678` | `4.333346` | `4.131691` | **95.35%** | **NO** (`d_max=1.0004`) | `models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/ref_solve_case3/PK_F1859_REF_C3_rf_u.csv` |
| **`PK_COST_C3_NORM`** (Fixed `*STATIC` normal) | `1425065.mmaster02` | -- | **1 (FAIL)** | -- | -- | -- | -- | **NO** (73 incs, `dt_min` 600 s) | `project_coordination/HPC_JOB_LEDGER.csv:L706`; `docs/validation/METHOD_C_COMPUTATIONAL_COST_REPORT.md:L90` |
| **`PK_COST_C3_COMB`** (Fixed RIKS narrow band) | `1425066.mmaster02` | -- | 0 | `0.058` | -- | -- | 56.35% (`43.65%` drop) | **NO** (locked at hole) | `docs/validation/METHOD_C_COMPUTATIONAL_COST_REPORT.md:L91` |
| **`PK_COST_EXT_C3_N`** (Fixed area-refined) | `1425098.mmaster02` | 146,747 | **1 (FAIL)** | `0.070048` | `5.134822` | `4.128885` | **80.41%** | **NO** (`dt_min` locked) | `results/validation/cost_analysis_extended/case3_normal_metrics.json` |
| **`PK_COST_EXT_C3_MC` (Method C, 60 cycles)** | `1425070.mmaster02` | `4,671` -> `26,611` peak | **0 (PASS)** | **`0.271923`** | `4.331822` | **`0.001695`** | **0.0391%** (`99.96%` drop) | **YES (2-ligament severance)** | `results/validation/cost_analysis_extended/case3_method_c_metrics.json` |

---

## 4. Corrected Production Job Status & Provenance Registry (Reconciled CSV)

All 8 jobs below were executed in `/scratch9/pr21vyci/runs/f1859_suite/` (`queue = entry_imfdfkmq`, `8 CPUs`, `24gb`, `48:00:00`, `submitted_at_utc = 2026-11-18T07:59:51Z..08:02:42Z`). Exact exit codes are sourced from `project_coordination/HPC_JOB_LEDGER.csv` (lines 673–680). Raw PBS/Abaqus solver log files (`.log`, `.sta`, `.msg`, `.dat`) are `MISSING` from the committed repository.

```csv
Job ID,Job Name,Category,Benchmark,Elements,Queue,Verified Status,Exit Code,Evidence Source
1424420.mmaster02,F1859_REF_C1,Reference,Case 1: Edge-Cracked Plate,13960,entry_imfdfkmq,COMPLETED,0,HPC_JOB_LEDGER.csv:L673 + PK_F1859_REF_C1_rf_u.csv (559 rows)
1424421.mmaster02,F1859_REF_C2,Reference,Case 2: Off-Axis Hole Plate,23965,entry_imfdfkmq,FAILED (post-peak cutback),1,HPC_JOB_LEDGER.csv:L674 + results/validation/f1859_four_benchmark_reference_comparison_summary.json (PK_F1859_REF_C2_rf_u.csv snapshot has 22 rows only)
1424422.mmaster02,F1859_REF_C3,Reference,Case 3: Notched Plate w/ Pins,12110,entry_imfdfkmq,FAILED (early onset cutback),1,HPC_JOB_LEDGER.csv:L675 + PK_F1859_REF_C3_rf_u.csv (72 rows)
1424423.mmaster02,F1859_REF_C5,Reference,Case 5: Seven-Hole Plate,15708,entry_imfdfkmq,FAILED (post-peak cutback),1,HPC_JOB_LEDGER.csv:L676 + PK_F1859_REF_C5_rf_u.csv (294 rows / 81.84% drop)
1424424.mmaster02,F1859_J2_C1,Adaptive Job-2,Case 1: Edge-Cracked Plate,20193,entry_imfdfkmq,COMPLETED,0,HPC_JOB_LEDGER.csv:L677 + PK_F1859_J2_C1_rf_u.csv (505 rows)
1424425.mmaster02,F1859_J2_C2,Adaptive Job-2,Case 2: Off-Axis Hole Plate,17280,entry_imfdfkmq,FAILED (post-peak cutback),1,HPC_JOB_LEDGER.csv:L678 + PK_F1859_J2_C2_rf_u.csv (557 rows)
1424426.mmaster02,F1859_J2_C3,Adaptive Job-2,Case 3: Notched Plate w/ Pins,45009,entry_imfdfkmq,FAILED (stalled at peak 0.33% drop),1,HPC_JOB_LEDGER.csv:L679 + PK_F1859_J2_C3_rf_u.csv (72 rows)
1424427.mmaster02,F1859_J2_C5,Adaptive Job-2,Case 5: Seven-Hole Plate,15411,entry_imfdfkmq,FAILED (post-peak cutback),1,HPC_JOB_LEDGER.csv:L680 + PK_F1859_J2_C5_rf_u.csv (874 rows)
```

---

## 5. Image Manifest (Commit-Pinned Mesh Figures)

All mesh comparison figures were committed at `bc76a877ed08f8f7ae3e5788f7f4c856e13ff172` and cataloged in `results/validation/f1859_image_manifest.json`:

| Image ID | Repo Relative Path | SHA-256 | Bytes | Commit-Pinned GitHub URL |
| :--- | :--- | :--- | :---: | :--- |
| `case_1_ref` | `results/figures/fig_f1859_ref_case_1_mesh.png` | `D1A6C3C33DD65516008477035C1CE6950243F8ED6B01644B91020924C96BF78A` | 1,848,365 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_ref_case_1_mesh.png` |
| `case_2_ref` | `results/figures/fig_f1859_ref_case_2_mesh.png` | `A18AB5E16487BA030B4ACE82A4FDD000D5BABF4C7BF917AF9280247B935C03DC` | 2,253,808 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_ref_case_2_mesh.png` |
| `case_3_ref` | `results/figures/fig_f1859_ref_case_3_mesh.png` | `670C53ED77DAFBD14749ABF1F0537F8239DFCF7D11E78165E061FD1DA232B175` | 1,472,996 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_ref_case_3_mesh.png` |
| `case_5_ref` | `results/figures/fig_f1859_ref_case_5_mesh.png` | `D88AC1FC522027B60C25AF62F385D642FE00B530D55B6B72D6AF34E10648BDDA` | 1,894,076 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_ref_case_5_mesh.png` |
| `case_1_adapt` | `results/figures/fig_f1859_adapt_case_1_mesh.png` | `D833F67D8191AF9EDCFE48CF3BDEF9771D6911E4D8B7D13B8B09812A32AAEDD7` | 2,657,474 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_adapt_case_1_mesh.png` |
| `case_2_adapt` | `results/figures/fig_f1859_adapt_case_2_mesh.png` | `77225B60F13260256C34662B0690E0AB1A0C502A1B2A0000798CBDAA8608CBE0` | 2,426,690 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_adapt_case_2_mesh.png` |
| `case_3_adapt` | `results/figures/fig_f1859_adapt_case_3_mesh.png` | `3FF86B36B178B6BBCF23EE4EEA53B5AC05388C2C07EE5B09B29E01BCCEE88949` | 2,294,378 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_adapt_case_3_mesh.png` |
| `case_5_adapt` | `results/figures/fig_f1859_adapt_case_5_mesh.png` | `3D70E07DD5364A15D19F353DD444D726798E0AC04553308D63D5BF2802CF5C77` | 1,961,026 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_adapt_case_5_mesh.png` |
| `composite` | `results/figures/fig_f1859_four_benchmark_composite.png` | `BA7C1BD50615B372ACBD80D54217B01ADD175F4D5C131B7B504539881129974D` | 7,871,222 | `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/bc76a877ed08f8f7ae3e5788f7f4c856e13ff172/results/figures/fig_f1859_four_benchmark_composite.png` |
