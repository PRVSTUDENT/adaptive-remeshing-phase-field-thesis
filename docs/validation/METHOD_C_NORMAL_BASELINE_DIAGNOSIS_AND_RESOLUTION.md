# Area-Refined Normal Baseline Diagnosis (Tasks 1, 2, and 5) and Pre-Submission Resolution Request

**Date:** `2026-12-04`  
**Goal / Dispatch:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`HND-METHOD-C-NORMAL-BASELINE-RESOLUTION-001`)  
**Handoff Reference:** `HND-METHOD-C-NORMAL-BASELINE-RESOLUTION-002`  
**Machine-Readable Evidence:** `results/validation/normal_baseline_resolution/diagnosis_case2_case5_case1.json`

---

## 1. Task 1 — Exact Log Diagnosis for Case 2 Area-Refined Normal (Job `1425097`)

Inspected `/scratchtemp/pr21vyci/runs/cost_analysis_extended/case2_normal/` (`PK_COST_CASE2_NORMAL.inp`, `.sta`, `.dat`, `.msg`, `f42_mixed_uel.for`):

- **Model & Verified UEL:** `33,085` physical elements (`99,255` layered elements, `89,261` DOFs, `89,209` active solver equations). Staged UEL verified on cluster: **`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`**.
- **Step Cards in `PK_COST_CASE2_NORMAL.inp`:**
  - Step 1: `*STEP, NAME=Step-1, NLGEOM=NO, INC=1000`, `*STATIC` `0.02, 1.0, 1.0E-14, 0.05`, `N_RP, 2, 2, 5.00000000e-03`. Completed cleanly in **25 converged increments** (`1` cutback at Inc `22` Attempt `1U`).
  - Step 2: `*STEP, NAME=Step-2, NLGEOM=NO, INC=20000`, `*STATIC` `0.002, 1.0, 1.0E-8, 0.002`, `N_RP, 2, 2, 9.39500000e-03` (no `*CONTROLS` card; default Abaqus `IA=5`, `I_0=4`).
- **Exact Cause of Premature Stop (Not Displacement Range Exhaustion):**
  - Prescribed displacement was **NOT** exhausted: Step 2 targeted `u2 = 0.009395 mm` (`step time = 1.0`), and the run stopped at `step time = 0.580` (`u2 = 0.0075497062 mm`, `RF2 = 0.45312899 kN`, `81.97%` of its `0.552822 kN` peak).
  - **Root cause:** **`***ERROR: TIME INCREMENT REQUIRED IS LESS THAN THE MINIMUM SPECIFIED`** (`dt_min = 1.0E-8`) triggered by monolithic Newton–Raphson divergence during brittle crack snap-through under pure monotonic displacement-controlled `*STATIC`.
  - **Increment & Cutback Record (`.sta` + `.msg` `ANALYSIS SUMMARY`):**
    - Converged increments: **`320`** (`25` Step 1 + `295` Step 2; `.msg` reports `321 INCREMENTS` including failed Inc `296`).
    - Last converged increment: **Step 2, Increment 295** (`step time = 0.580`, `dt = 1.000e-08`, `u2 = 0.0075497062 mm`, `RF2 = 0.45312899 kN`).
    - Cutbacks: **`13` total** (`1` in Step 1 at Inc `22` Attempt `1U`; **`12` in Step 2** across consecutive Incs `291`–`296`, `2U` each, shrinking `dt` from `0.002` down to `1.000e-08`).
    - Failed increment: **Step 2, Increment 296** (`Attempt 1U` at `dt = 1.500e-08`, `Attempt 2U` at `dt = 1.000e-08`), `1,094` total iterations, `2,650 s` wallclock (`2,640 s` CPU).
  - **Verbatim `.msg` Divergence Signature (Inc `296`, Attempt `2U`):**
    - `DOF 3` phase-field increment grew `0.216 -> 0.225 -> 0.297` (nodes `18075` / `19450`) while `LARGEST SCALED RESIDUAL FORCE` jumped from `2.153E-04` (Iter 4) to `1.153E-03` (Iter 5, node `18074 DOF 2`), emitting:
      ```text
      ***NOTE: THE SOLUTION APPEARS TO BE DIVERGING. CONVERGENCE IS JUDGED UNLIKELY.
      ***ERROR: TIME INCREMENT REQUIRED IS LESS THAN THE MINIMUM SPECIFIED
      ***ERROR: THE ANALYSIS HAS BEEN TERMINATED DUE TO PREVIOUS ERRORS.
      ```
  - **Warnings Audit:** `0 WARNING MESSAGES DURING ANALYSIS`, `0 NUMERICAL PROBLEM MESSAGES`, `0 NEGATIVE EIGENVALUE MESSAGES`, `NLGEOM=NO`, zero mesh distortion warnings (`9` benign input-processing warnings only).

---

## 2. Task 2 — Exact Log Confirmation for Case 5 Area-Refined Normal (Job `1425228`)

Inspected `/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_normal/` (`PK_COST_CASE5_NORMAL.inp`, `.sta`, `.dat`, `.msg`, `f42_mixed_uel.for`):

- **Model & Verified UEL:** `155,054` physical elements (`465,162` layered elements, `417,752` DOFs, `417,700` active solver equations).
  - **Verified UEL SHA-256 on cluster:** **`D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`** (`PARAMETER(N_CAPACITY=200000)` on lines 65, 171, 845; previously approved under `HND-METHOD-C-COST-C5N-002` with 100% mathematical parity to `CE8D5EDC...`). Note: `CE8D5EDC...` has `N_CAPACITY=150000` and aborts at Step 1 Inc 0 on `155,054` elements (`Job 1425107: ERROR: PHYSIDX out of bounds: 150001`).
- **Step Cards in `PK_COST_CASE5_NORMAL.inp`:**
  - Step 1: `*STEP, NAME=Step-1, NLGEOM=NO, INC=1000`, `*STATIC` `0.02, 1.0, 1.0E-14, 0.05`, `N_RP, 2, 2, 5.00000000e-03`. Completed cleanly in **22 converged increments** (`0` cutbacks).
  - Step 2: `*STEP, NAME=Step-2, NLGEOM=NO, INC=20000`, `*STATIC` `0.002, 1.0, 1.0E-8, 0.002`, `N_RP, 2, 2, 1.01050000e-02` (no `*CONTROLS` card).
- **Confirmed Cutback / `dt_min` Termination:**
  - Stopped on the exact same error: **`***ERROR: TIME INCREMENT REQUIRED IS LESS THAN THE MINIMUM SPECIFIED`** (`dt_min = 1.0E-8`) at **`step time = 0.162`**, **`u2 = 0.0058287043 mm`**, **`RF2 = 0.60098662 kN`** (`18.36%` load drop from its `0.736124 kN` peak).
  - Converged increments: **`109`** (`22` Step 1 + `87` Step 2; `.msg` reports `110 INCREMENTS` including failed Inc `88`).
  - Last converged increment: **Step 2, Increment 87** (`step time = 0.162`, `dt = 1.448e-08`, `u2 = 0.0058287043 mm`, `RF2 = 0.60098662 kN`).
  - Cutbacks: **`12` total** (`0` in Step 1; **`12` in Step 2** across Incs `82, 84, 85, 86, 87, 88`, `2U` each, shrinking `dt` from `0.002` down to `1.000e-08`).
  - Failed increment: **Step 2, Increment 88** (`Attempt 1U` at `dt = 2.173e-08`, `Attempt 2U` at `dt = 1.000e-08`), `403` total iterations, `5,011 s` wallclock (`4,990 s` CPU).
  - **Verbatim `.msg` Divergence Signature (Inc `88`, Attempt `2U`):** `DOF 3` increment grew `0.223 -> 0.249 -> 0.319` (nodes `115244` / `93396`), `LARGEST SCALED RESIDUAL FORCE` jumped `-2.220E-04` (Iter 3) to `-3.943E-04` (Iter 4, node `122351 DOF 2`), emitting `***NOTE: THE SOLUTION APPEARS TO BE DIVERGING` followed by `***ERROR: TIME INCREMENT REQUIRED IS LESS THAN THE MINIMUM SPECIFIED`. `0` analysis warnings.

---

## 3. Task 5 — Case 1 Area-Refined Normal Confirmation (No Re-Run)

- **Job `1425082.mmaster02` (`PK_COST_CASE1_NORMAL`, `30,056` physical elements, `80,876` DOFs, frozen UEL `CE8D5EDC...`)** already completed cleanly to full severance (`THE ANALYSIS HAS COMPLETED SUCCESSFULLY`, `22` Step 1 + `528` Step 2 = `550` converged increments, `8` Step-2 cutbacks down to `dt = 6.180e-7` at Inc `226` before recovering, `3,997 s` walltime). **Not re-run.**
- **Peak Difference Documented as Mesh Sensitivity (Not a Solver Failure):**
  - Area-refined normal `1425082` peak `RF2 = 0.763347 kN` vs Method C (`1425061` / `1425354`) peak `RF2 = 0.824695 kN` (`+8.04%` relative to normal).
  - Cause: Mesh-resolution sensitivity at crack initiation. The fixed area-refined mesh (`30,056` elements) resolves the initial notch tip at fine `h_ref` from Step 1 elastic loading onward, whereas Method C starts on the `2,906`-element coarse Cycle-0 mesh and transitions to `5,417` elements at Cycle 1 peak.
- **Terminal Agreement Verified:**
  - Area-refined normal `1425082` terminal `RF2 = 0.000725 kN` (`u2 = 0.008401 mm`) vs Method C final-stage full-area `1425354` terminal `RF2 = 0.000733 kN` (`u2 = 0.009896 mm`) — agreement within `0.000008 kN` (`0.001%` of peak).

---

## 4. Two Pre-Submission Decisions Required from Muse Before Launching Tasks 3 & 4

Per the coordination loop (`AGY coordinates with Muse via the bridge whenever it hits a blocker, and WAITS`), zero PBS jobs have been submitted yet (cumulative count remains **109**; Jobs `1425369` and `1424916` untouched). Two concrete items require confirmation before launching Tasks 3 & 4 on `/scratch/pr21vyci/runs/normal_baseline_resolution/`:

1. **`BLOCKER-NBR-01` (Task 4 Case 5 UEL Capacity):**
   - `CE8D5EDC...` has `N_CAPACITY=150000` and cannot run `155,054` physical elements (proven 4-second abort in Job `1425107`).
   - Request authorization to use **`CE8D5EDC...` for Task 3 (Case 2, `33,085` elements)** and the **previously approved `D9C47D11...` (`N_CAPACITY=200000`, mathematical parity with `CE8D5EDC...`, approved in `HND-METHOD-C-COST-C5N-002`) for Task 4 (Case 5, `155,054` elements)**.
2. **`BLOCKER-NBR-02` (Tasks 3 & 4 Step-2 Solver Strategy):**
   - Both `1425097` and `1425228` already drove `*STATIC` all the way down to `dt_min = 1.0E-8` (`du2 ~ 4.4e-11 mm`) and still diverged on brittle snap-through.
   - **Option B (Recommended — `*STATIC, RIKS`):** Switch Step 2 to `*STATIC, RIKS` (`0.001, 1.0, 1.0E-14, 0.002, 1.0`, `INC=20000`, `*CONTROLS, PARAMETERS=TIME INCREMENTATION` with `IA=15`), matching Method C's exact Step-2 arc-length solver while keeping the exact same fixed meshes, UEL, and Step-1 elastic ramp. Arc-length control can traverse vertical brittle drops and snap-backs (`du2 < 0`) cleanly to severance.
   - **Option A (Strengthened `*STATIC`):** Keep monotonic `*STATIC`, halve `dt_init`/`dt_max` (`0.002 -> 0.001`), lower `dt_min` (`1.0E-8 -> 1.0E-14`), raise `INC=40000`, and add `*CONTROLS, PARAMETERS=TIME INCREMENTATION` (`IA=15, I_0=8, I_R=12`). Note: if the equilibrium path exhibits true snap-back (`du2 < 0`), monotonic `*STATIC` may still stall at the same snap-through point.

---

## 5. Execution Status Update (`2026-12-05 06:13 CET`, Option B Approved under `HND-METHOD-C-NORMAL-BASELINE-RESOLUTION-002`)

- **Case 5 `*STATIC, RIKS` (`Job 1425705.mmaster02`, `155,054` elements, UEL `D9C47D11...`):** **COMPLETED (`Exit_status = 0`)** in `07:57:26` PBS walltime (`28,601.0 s` solver wall, `430` converged increments, `LPF = 1.010`), traversing 25 snap-back reversals to full severance (**`peak_rf2 = 0.743665 kN`**, **`terminal_rf2 = 0.000838 kN`**, `0.1127%` of peak, **`u2 = 0.010156 mm`**). See `docs/validation/METHOD_C_NORMAL_BASELINE_CASE5_RIKS_VALIDATION.md` and `results/validation/normal_baseline_resolution/case5_normal_riks_validation.json`.
- **Case 2 `*STATIC, RIKS` (`Job 1425704.mmaster02`, `33,085` elements, UEL `CE8D5EDC...`):** **STILL RUNNING (`R`)** on `mnode014/1` (`15:47:59` elapsed walltime / `15:34:58` CPU at `99%`, checked `2026-12-05 06:32 CET`; Step 2 RIKS Increment `3550`, `LPF = 0.9125`, `u2 = 0.00901033 mm`, `RF2 = 0.00242754 kN`), left completely untouched. Full Task 6 normal-baseline comparison (Cases 1, 2, 5) awaits completion of Job `1425704`.
