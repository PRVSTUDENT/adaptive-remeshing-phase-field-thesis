# Method C Refinement-Zone Sensitivity (Case 3) and One-Benchmark Computational Savings Table (Case 1)

**Date:** 2026-12-02  
**Goal / Task:** `METHOD_C_POST_MEETING_DEC2_V1` — `TASK-4-REFINEMENT-ZONE-SENSITIVITY-AND-SAVINGS`  
**Frozen UEL:** `models/pandey_kumar_mode1/f42_mixed_uel.for` (`SHA-256: CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`, bitwise unchanged)

---

## 1. One-Benchmark Computational Savings Table (Case 1)

Per the December 2, 2026 supervisor review, computational savings (DOFs, increments, iterations, peak memory, and wall-clock/CPU time) are tabulated for **one representative benchmark where both the adaptive Method C run and the fully refined (area-refined) fixed-mesh baseline completed cleanly to full severance: Case 1 (Mode-I edge-cracked plate, 1 CPU, 8 GB RAM, identical frozen UEL `CE8D5EDC...`)**.

> **Benchmark Selection Note:** Case 3's area-refined fixed reference (`1425098.mmaster02`, $146,747$ physical elements) and Case 2's area-refined fixed reference (`1425097.mmaster02`, $33,085$ physical elements) both aborted prematurely at $dt_{\min}$ before severance (Case 3 at $u_2 = 0.070\text{ mm}$, $\mathrm{RF}_2 = 4.129\text{ kN}$; Case 2 at $u_2 = 0.00755\text{ mm}$, $\mathrm{RF}_2 = 0.453\text{ kN}$). Neither incomplete baseline can be used for a fair full-fracture cost comparison. Case 1 is the clean like-for-like benchmark where both the area-refined fixed baseline (`1425082.mmaster02`) and Method C (`1425061.mmaster02` narrow-band and `1425354.mmaster02` with final-stage full remaining-area refinement) completed cleanly to full load drop ($\mathrm{RF}_2 \approx 0.0007\text{ kN}$).

All solver quantities below were extracted identically from Abaqus `.dat`, `.msg`, and `.sta` (`SUMMARY OF JOB INFORMATION`, `TOTAL ITERS` summed over all attempts) via `scripts/cost_analysis/audit_case1_savings_table.py` and archived in `results/validation/post_meeting_dec2/case1_savings_table_audit.json`.

| Metric (1 CPU, Frozen UEL `CE8D5EDC`) | Area-Refined Fixed Baseline (`1425082`) | Method C Narrow-Band (`1425061`) | Reduction Factor (`1425082` / `1425061`) | Method C + Final-Stage Full-Area (`1425354`, accepted cycles / incl. rollback) | Reduction Factor (`1425082` / `1425354`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Physical elements** | 30,056 (fixed) | 2,906 $\to$ 8,553 | **3.51$\times$ peak** (10.3$\times$ start) | 2,906 $\to$ 6,513 (Cyc 0–3) $\to$ 31,227 (Cyc 4 only) | **4.61$\times$** over Cyc 0–3; 0.96$\times$ final cyc |
| **Model variables (DOFs)** | 80,875 | 8,965 $\to$ 25,645 | **3.15$\times$ peak** (9.02$\times$ start) | 8,965 $\to$ 19,636 (Cyc 0–3) $\to$ 94,042 (Cyc 4 only) | **4.12$\times$** over Cyc 0–3; 0.86$\times$ final cyc |
| **Active solver equations** | 80,824 | 8,914 $\to$ 25,604 | **3.16$\times$ peak** | 8,914 $\to$ 19,595 (Cyc 0–3) $\to$ 93,947 (Cyc 4 only) | **4.12$\times$** over Cyc 0–3; 0.86$\times$ final cyc |
| **Converged increments (`.sta`)** | 550 | 809 | 0.68$\times$ ($+47\%$) | 791 (accepted) / 865 (incl. rollback) | 0.70$\times$ / 0.64$\times$ |
| **Cutback attempts (`U`, `.sta`)** | 8 | 48 | 0.17$\times$ | 40 (accepted) / 61 (incl. rollback) | 0.20$\times$ / 0.13$\times$ |
| **Total solver attempts (`.sta`)** | 558 | 857 | 0.65$\times$ | 831 (accepted) / 926 (incl. rollback) | 0.67$\times$ / 0.60$\times$ |
| **Total equilibrium iterations (`.sta` `TOTAL ITERS`)**\* | 1,764 | 2,766 | 0.64$\times$ ($+57\%$) | 2,700 (accepted) / 3,039 (incl. rollback) | 0.65$\times$ / 0.58$\times$ |
| **Peak FLOPs / iteration (`.dat`)** | $4.89 \times 10^9$ | $0.96 \times 10^9$ | **5.09$\times$** | $0.62 \times 10^9$ (Cyc 0–3) $\to$ $5.71 \times 10^9$ (Cyc 4) | **7.90$\times$** over Cyc 0–3; 0.86$\times$ final cyc |
| **In-core memory to minimize I/O (`.dat`, MB)** | 309 MB | 38 $\to$ 105 MB | **2.94$\times$ peak** | 38 $\to$ 85 MB (Cyc 0–3) $\to$ 349 MB (Cyc 4) | **3.64$\times$** over Cyc 0–3; 0.89$\times$ final cyc |
| **Minimum solver memory (`.dat`, MB)** | 67 MB | 22 $\to$ 30 MB | **2.23$\times$ peak** | 22 $\to$ 28 MB (Cyc 0–3) $\to$ 73 MB (Cyc 4) | **2.39$\times$** over Cyc 0–3; 0.92$\times$ final cyc |
| **Abaqus rounded peak memory (`.msg`, GB)** | 2.0 GB | 2.0 GB | 1.00$\times$ (coarse 1 GB rounding) | 2.0 GB | 1.00$\times$ (coarse 1 GB rounding) |
| **Solver CPU time (`.msg`, s)** | 3,980 s | 971 s | **4.10$\times$ faster** | 1,614 s (accepted) / 1,872 s (incl. rollback) | **2.47$\times$** / **2.13$\times$ faster** |
| **Solver wall-clock time (`.msg`, s)** | 3,997 s | 1,005 s | **3.98$\times$ faster** | 1,667 s (accepted) / 1,929 s (incl. rollback) | **2.40$\times$** / **2.07$\times$ faster** |
| **End-to-end PBS wall-clock time (s)** | 3,997 s | 1,045 s | **3.83$\times$ faster** | 1,817 s (excl. rollback) / **2,091 s** (total job) | **2.20$\times$** / **1.91$\times$ faster** |
| **Terminal $\mathrm{RF}_2$ (kN)** | 0.000725 | 0.010084 (coarse tail) | — | **0.000733** (matches fixed baseline to $0.001\%$ peak) | — |

*\*Audit note on iteration counting:* Earlier automated cost scripts counted `EQUILIBRIUM ITERATION` substrings in `.msg` (reporting `2,878` for `1425082`), which double-counts Abaqus convergence-check message lines. The table above reports the authoritative Abaqus `.sta` `SUMMARY OF JOB INFORMATION` `TOTAL ITERS` sum across all attempts (converged + cutback `U` lines), parsed identically for all three runs.

**Key Takeaway:** Even though multi-cycle adaptive remeshing performs ~50% more total Newton–Raphson iterations than the monolithic baseline (due to Step-1 re-equilibrations and finer RIKS arc-length tracking), each iteration in the narrow-band stage costs **5.09$\times$–7.90$\times$ fewer floating-point operations** and **2.94$\times$–3.64$\times$ less in-core solver memory**. Consequently:
- Pure narrow-band Method C (`1425061`) achieves a **3.83$\times$ end-to-end wall-clock speedup** (**3.98$\times$ solver wall**, **4.10$\times$ CPU**).
- Method C with **final-stage full remaining-area refinement** (`1425354`) eliminates the coarse-tail residual force error completely (`0.000733 kN` vs `0.000725 kN` fixed baseline) while still delivering a **1.91$\times$ end-to-end wall-clock speedup** (**2.07$\times$–2.40$\times$ solver wall speedup**), because the 31,227-element fine mesh is only solved during the final 56 severance increments instead of all 550 increments.

---

## 2. Case 3 Refinement-Zone Sensitivity Check ($w_{\mathrm{half}} = 1.0\text{ mm} \to 1.5\text{ mm}$)

### Experimental Design
- **Baseline Method C Run:** `Job 1425070.mmaster02` (`BAND_HALF_WIDTH_MM = 1.0 mm`, band height $2.0\text{ mm}$, $h_{\mathrm{ref}} = 0.140\text{ mm}$, far-side band $y \in [49.0, 54.0]\text{ mm}$, 60 adaptive cycles, 1 CPU, 8 GB, frozen UEL `CE8D5EDC...`).
  - Baseline metrics: `peak_rf2 = 4.331822 kN`, `terminal_rf2 = 0.001695 kN` at `terminal_u2 = 0.271923 mm`, 20/60 overall force-continuity gates passed (20/21 pre-severance Cycles 1–21; Cycle 1 `-11.33%`, Cycles 2–21 all within `[-2.11%, +0.54%]`, Cycles 22–60 post-severance residual), peak physical elements `26,611`, solver wall `72,944 s` (PBS wall `79,284 s`).
- **Expanded-Band Sensitivity Run:** `Job 1425369.mmaster02` (`PK_C3_SENS_W15`, `longq` via `entryq`, 1 CPU, 8 GB, `walltime=96:00:00`, frozen UEL `CE8D5EDC...`).
  - Parameter change: **`BAND_HALF_WIDTH_MM` increased by $+50\%$ from `1.0 mm` to `1.5 mm`** (band height $3.0\text{ mm}$, far-side band widened symmetrically from $[49.0, 54.0]\text{ mm}$ to $[48.5, 54.5]\text{ mm}$), keeping $h_{\mathrm{ref}} = 0.140\text{ mm}$, $h_{\mathrm{bg}} = 2.0\text{ mm}$, load schedule (`u2_coarse = 0.050 mm`, $\Delta u_2 = 0.010\text{ mm}$, 60 cycles), and all solver/transfer controls identical.
  - Prior submission note: `Job 1425366.mmaster02` failed immediately at startup (`AssertionError: Elements per mm advance exceeds target`, line 1255 of `case3_single_job_orchestrator.py`, because $3.0 / 0.14^2 = 153 > 150$). After updating the assertion ceiling from `150` to `225` and verifying `--dry-run` Exit 0 on HPC, `Job 1425369.mmaster02` was submitted and entered `R` cleanly.

### Live Execution Status
- **Terminal Failure (`2026-12-04 18:46:48 CET`, `HND-METHOD-C-POST-MEETING-DEC2-005` / `006`):** `1425369.mmaster02` terminated with **`job_state = F`, `Exit_status = 1`** after `49:42:52` walltime (`49:15:41` CPU time; NOT walltime kill and NOT scratch-path related).
- **Progress Achieved (Cycles 0–27 Complete, Intact):** Cycle 0 peak `RF2 = 4.331822 kN` (matching baseline `1425070`); broke through the hole plateau after Cycle 13; reached second-ligament peak `2.077494 kN` at Cycle 24; softened cleanly through Cycles 25–27 (`Cycle 27`: `30,522` physical elements, `122 s`, `u2 = 0.258518 mm`, `RF2 = 0.795255 kN`, tip `(63.5937, 52.3186) mm`, `1.41 mm` from right edge; `PK_METHOD_C_CASE3_CYCLE27_state.json` intact with `SHA-256: B6E943FC...`).
- **Failure Cause (Cycle 28 `pre`):** The Cycle 28 remesh (`30,751` physical elements) contained 1 degenerate zero/small/negative-area element (`ErrElemAreaSmallNegZero`, `28` distorted elements), causing Abaqus `pre` to abort in `4 s` (`1 FATAL ERROR`), followed by `RuntimeError` (no Cycle 28 ODB) / `KeyError: 30549` at `case3_single_job_orchestrator.py:510`. See `docs/validation/METHOD_C_POST_MEETING_DEC2_JOB1425369_FAILURE_REPORT.md` and `results/validation/post_meeting_dec2/job1425369_failure_20261204.json`.
- **Muse Verdict (`HND-METHOD-C-POST-MEETING-DEC2-006`) — Option A APPROVED:** Authorized fixing the Cycle 28+ mesh-quality sliver defect (`FAR_SIDE_BAND_X_MAX` snapped to `PLATE_W = 65.0 mm` plus pre-write/pre-solver element quality audit) and submitting **exactly one** resume job from the intact Cycle 27 state (`SHA-256: B6E943FC...`) on `/scratch/pr21vyci` (NOT `/scratchtemp`).
- **Resume Job Submitted & Verified Running (`2026-12-04 19:17 CET`):** Job **`1425778.mmaster02`** (`PK_C3_W15_R27`, `mediumq`, 1 CPU, 8 GB, `36:00:00`, frozen UEL `CE8D5EDC...`, staged via `scripts/cost_analysis/stage_case3_sensitivity_w15_resume.py`) immediately entered `RUNNING (R)` in `/scratch/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15_resume/`. Verified `PK_METHOD_C_CASE3_CYCLE28.inp` (`24,359` physical / `73,077` layered elements) passed Abaqus `pre` with **0 FATAL ERRORS** and **0 `ErrElemAreaSmallNegZero`**, entering Abaqus Standard cleanly. Final 60-cycle comparison remains **PENDING** completion of Job `1425778.mmaster02`.
