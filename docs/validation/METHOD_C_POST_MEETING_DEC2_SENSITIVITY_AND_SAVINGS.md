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

### Execution Record and 60-Cycle Comparison (`1425369` + `1425778` vs `1425070`)

- **Cycles 0–27 (`Job 1425369.mmaster02`, `PK_C3_SENS_W15`, `longq` on `mnode001/1`):** Solved Cycles 0–27 (`49:42:52` PBS wall / `49:15:41` PBS CPU; `175,629.0 s` solver wall / `173,977.0 s` solver CPU) before aborting in Cycle 28 `pre` (`Exit_status = 1`) due to 1 degenerate zero/small/negative-area element (`ErrElemAreaSmallNegZero`). Cycle 27 state file `PK_METHOD_C_CASE3_CYCLE27_state.json` was verified intact on cluster (`SHA-256: B6E943FC0B2014761B55B8AB2D38063F7A0548FCAFF3A5341DF3FA0A91B042A1`) alongside frozen UEL `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`.
- **Cycles 28–60 Resume (`Job 1425778.mmaster02`, `PK_C3_W15_R27`, `mediumq` on `mnode014/7`):** Authorized under `HND-METHOD-C-POST-MEETING-DEC2-006` (Option A) with `FAR_SIDE_BAND_X_MAX` snapped to `PLATE_W = 65.0 mm` and pre-write/pre-solver element quality audits on `/scratch/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15_resume/`. Confirmed **`job_state = F`**, **`Exit_status = 0`**, PBS walltime **`02:47:54`** (`10,074 s`), PBS CPU **`02:40:37`** (`9,637 s`, `99%` CPU), `mem = 2,067,564 kb`, solver wall **`3,400.0 s`** (`3,181.0 s` CPU) across Cycles 28–60.
- **Cycle 28–29 Resume Transient & Full Severance:** On resume, the orchestrator's `[Tip Extraction Repair]` (`ref_y = 70.0000`) temporarily anchored Cycle 28 to the primary front `(35.9479, 60.9847) mm` (`24,359` physical elements, `+29.34%` Step 1 stiffness jump `0.795255 -> 1.028580 kN`, terminal `u2 = 0.275850 mm`, `RF2 = 0.641008 kN`). At Cycle 29 (`ref_y = 52.1031`), the full far-side band (`30,140` physical elements, with `x_max = 65.0 mm` snap) restored and **cleanly severed the second ligament to the `65.0 mm` right edge** (`tip = (65.0000, 52.0455) mm`, `RF2 = 0.001302 kN`), holding that severed equilibrium identically through Cycle 60 (`u2 = 0.275926 mm`, `RF2 = 0.001302 kN`, `0.0301%` of peak, **`99.97%` load drop**).

All 60-cycle quantities below were extracted identically from `.dat`, `.sta`, `.msg`, `.inp`, and `_state.json` via `scripts/cost_analysis/extract_post_meeting_dec2_bundle.py` and `scripts/cost_analysis/analyze_and_plot_post_meeting_dec2.py`, archived in `results/validation/post_meeting_dec2/case3_sensitivity_w15_metrics.json` and `case3_sensitivity_w15_metrics.csv`.

| Metric (Case 3, 1 CPU, Frozen UEL `CE8D5EDC`) | Baseline $w_{\mathrm{half}} = 1.0\text{ mm}$ (`1425070`) | Expanded $w_{\mathrm{half}} = 1.5\text{ mm}$ (`1425369` + `1425778`) | Difference / Ratio (`w1.5` vs `w1.0`) |
| --- | ---: | ---: | ---: |
| **Adaptive cycles / total solver jobs** | 60 / 61 | 60 (C0–27 + C28–60) / 61 | Identical cycle budget |
| **Initial / peak / terminal physical elements** | 4,671 / 26,611 / 26,611 | 4,671 / **30,522** / 30,140 | **$+14.70\%$** peak elements ($+13.26\%$ terminal) |
| **Peak active DOFs** | 79,697 | **91,334** | **$+14.60\%$** peak DOFs |
| **Peak reaction force $\mathrm{RF}_2$ (kN)** | 4.331822 ($u_2 = 0.056095\text{ mm}$) | **4.331822** ($u_2 = 0.056095\text{ mm}$) | **$0.0000\%$** (identical Cycle 0 peak) |
| **Second-ligament peak $\mathrm{RF}_2$ (kN)** | 2.049313 (Cycle 18, $u_2 = 0.224105\text{ mm}$) | **2.077494** (Cycle 24, $u_2 = 0.226474\text{ mm}$) | $+1.375\%$ |
| **Severance cycle ($x_{\mathrm{tip}} = 65.0\text{ mm}$, $\mathrm{RF}_2 < 5\%$ peak)** | Cycle 22 | **Cycle 29** | $+7$ cycles (longer hole plateau in Cycles 9–13) |
| **Terminal displacement $u_2$ (mm)** | 0.271923 | **0.275926** | $+0.004003\text{ mm}$ ($+1.47\%$) |
| **Terminal reaction force $\mathrm{RF}_2$ (kN)** | 0.001695 ($0.0391\%$ peak) | **0.001302** ($0.0301\%$ peak) | Both **$<5\%$ peak** ($99.96\%$ vs **$99.97\%$** drop) |
| **Terminal crack tip $(x, y)$ (mm)** | $(65.0000,\; 52.0000)$ | **$(65.0000,\; 52.0455)$** | Full right-edge severance ($\Delta y = 0.0455\text{ mm}$) |
| **Converged increments (`.sta`) / cutbacks** | 10,433 / 642 | **18,760** / 1,499 | $1.80\times$ increments |
| **Total equilibrium iterations (`.sta` `TOTAL ITERS`)** | 48,408 (69,972 `.msg` lines) | **81,422** (119,668 `.msg` lines) | $1.68\times$ `.sta` iterations |
| **Pre-severance force-continuity gates (C2–27 / C1–21)** | 20/21 C1–21 (`C1`: $-11.33\%$, `C2–21` $\le 2.11\%$) | **26/26** C2–27 (`C1`: $-11.30\%$, `C2–27` $\le 2.34\%$) | 100% pre-severance C2+ gate pass in both |
| **Overall 60-cycle continuity gates passed** | 20 / 60 ($33.33\%$, post-sev noise) | **57 / 60** ($95.00\%$; only C1, C28, C29) | C30–60 residual held $0.00\%$ delta |
| **Damage monotonicity (non-healing)** | PASS | **PASS** ($d_{\max} = 1.0$) | Zero healing |
| **Total solver wall-clock time (`.msg`, s)** | 72,944.0 s (20.26 h) | **179,029.0 s** (49.73 h: 175,629 + 3,400 s) | **$2.45\times$** solver wall time |
| **Total solver CPU time (`.msg`, s)** | 72,229.0 s (20.06 h) | **177,158.0 s** (49.21 h: 173,977 + 3,181 s) | **$2.45\times$** solver CPU time |
| **Combined PBS wall-clock time (s)** | 79,284.0 s | **189,046 s** (`49:42:52` + `02:47:54`) | **$2.38\times$** PBS wall time |

**Sensitivity Conclusion:** Increasing the adaptive narrow-band half-width by $+50\%$ ($w_{\mathrm{half}} = 1.0 \to 1.5\text{ mm}$) preserves the exact Cycle 0 initiation peak (`4.331822 kN`, `0.0000%` difference), second-ligament peak (`2.0775` vs `2.0493 kN`, $+1.38\%$), final crack trajectory (`y_tip = 52.0455` vs `52.0000 mm` at `x = 65.0 mm`), and complete specimen severance (`99.97%` vs `99.96%` load drop). The modest $+14.7\%$ increase in peak element count (`30,522` vs `26,611`) caused the crack-tip arrest around the central hole (`Cycles 9–13`) to spend three cycles (`Cycles 9, 11, 13` at ~`49.4k–54.9k s` each) instead of one (`Cycle 10` at `44.9k s`), amplifying total solver wall time by **$2.45\times$** (`49.73 h` vs `20.26 h`). Thus, $w_{\mathrm{half}} = 1.0\text{ mm}$ is confirmed as both mesh-converged for global fracture response and strongly preferable computationally.

**Evidence Figure:** [fig_case3_sensitivity_w15_vs_w10.png](../../results/figures/fig_case3_sensitivity_w15_vs_w10.png)  
**Metrics Files:** [case3_sensitivity_w15_metrics.json](../../results/validation/post_meeting_dec2/case3_sensitivity_w15_metrics.json), [case3_sensitivity_w15_metrics.csv](../../results/validation/post_meeting_dec2/case3_sensitivity_w15_metrics.csv)
