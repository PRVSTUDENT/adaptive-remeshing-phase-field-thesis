# Case 5 Area-Refined Normal `*STATIC, RIKS` Validation (`Job 1425705.mmaster02`) vs Method C (`1425158`)

**Date:** `2026-12-05`  
**Goal / Dispatch:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (Case 5 contribution under `HND-METHOD-C-POST-MEETING-DEC2-007`)  
**UEL Verified on Cluster:** `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114` (`N_CAPACITY=200000`, mathematical parity with frozen `CE8D5EDC...`)  
**Machine-Readable Evidence:** [case5_normal_riks_validation.json](../../results/validation/normal_baseline_resolution/case5_normal_riks_validation.json), [case5_riks_vs_method_c_bundle.json](../../results/validation/normal_baseline_resolution/case5_riks_vs_method_c_bundle.json)  
**Comparison Figure:** [fig_case5_riks_vs_method_c.png](../../results/figures/fig_case5_riks_vs_method_c.png)

> **Scope Note (Case 2 Pending):** Case 2 area-refined `*STATIC, RIKS` (`Job 1425704.mmaster02`, `33,085` elements, UEL `CE8D5EDC...`) remains **`RUNNING (R)`** on `mnode014/1` (`15:29:52` elapsed at `2026-12-05 06:13 CET`, finishing the RIKS tail to `LPF = 1.0`) and was left completely untouched. Therefore, the full normal-baseline Task 6 comparison across Cases 1, 2, and 5 cannot be completed yet; this record documents only the completed Case 5 contribution and reports Case 2 as running.

---

## 1. Terminal State & Solver Verification (`qstat -fx 1425705.mmaster02`)

- **Job ID / Name:** `1425705.mmaster02` (`PK_NORM_C5_RIKS`, `mediumq` via `entryq`, `mnode014/2`, 1 CPU, 8 GB, `36:00:00` limit).
- **Terminal State:** **`job_state = F`**, **`Exit_status = 0`** (finished `Fri Dec 4 22:39:14 CET 2026`).
- **PBS Resource Usage:** Walltime **`07:57:26`** (`28,646 s`), CPU time **`07:53:59`** (`28,439 s`, `99%` CPU), `mem = 3,399,884 kb`, `vmem = 7,923,700 kb`.
- **Abaqus Solver Completion:** `THE ANALYSIS HAS COMPLETED SUCCESSFULLY` (Step 2 RIKS terminated cleanly upon `LOAD PROPORTIONALITY FACTOR NOW EXCEEDS THE MAXIMUM VALUE SPECIFIED`, `LPF = 1.010 > 1.0` at Step 2 Inc `408`). Zero analysis warnings, zero errors.
- **Discretization:** `155,054` physical elements (`465,162` 3-layer elements, `139,251` nodes, `417,752` active DOFs).
- **Solver Effort (authoritative `.sta` / `.msg` `ANALYSIS SUMMARY`):** `430` converged increments (`22` Step 1 + `408` Step 2 RIKS), `53` cutbacks (`483` total attempts), `1,827` equilibrium iterations, **`28,601.0 s`** (`7.94 h`) solver wall time, **`28,400.0 s`** solver CPU time, `4,096.0 MB` peak memory. *(Note: the automated `extract_cost_metrics.py` summary counted all `483` `.sta` rows and `2,701` `.msg` `ITERATION` lines; authoritative Abaqus counts are `430` converged increments, `53` cutbacks, and `1,827` iterations.)*

---

## 2. Mechanical Response & Severance Verification

- **Peak Reaction Force:** **`RF2_peak = 0.743665 kN`** at **`u2 = 0.005874 mm`**.
- **Brittle Snap-Back Traversal:** Step-2 `*STATIC, RIKS` cleanly traversed **`25` negative-$\Delta\mathrm{LPF}$ / $u_2$-reversal snap-back increments** past the old `*STATIC` cutback barrier (`u2 = 0.005829 mm`), crossing below 5% of peak (`0.03718 kN`) at `u2 = 0.007588 mm` (`RF2 = 0.037074 kN`).
- **Terminal State & Severance Confirmation:** **`terminal_u2 = 0.010156 mm`**, **`terminal_rf2 = 0.000838 kN`** (**`0.1127%` of peak**, **`99.89%` load drop**), confirming **complete specimen severance** well below the $5\%$ peak threshold.

---

## 3. Comparison vs Method C (`1425158`) and Original `*STATIC` Normal (`1425228`)

| Metric (Case 5, 7-Hole Plate, 1 CPU, 8 GB) | Original `*STATIC` Normal (`1425228`, `D9C47D11`) | New `*STATIC, RIKS` Normal (`1425705`, `D9C47D11`) | Method C Adaptive (`1425158`, `CE8D5EDC`) |
| --- | ---: | ---: | ---: |
| **Completion status** | Aborted at `dt_min = 1e-8` (18.36% drop) | **Completed to LPF > 1.0** (full severance) | Completed 5 cycles (80.92% drop) |
| **Physical elements / peak DOFs** | 155,054 / 417,752 | 155,054 / 417,752 | 2,566 $\to$ **15,708** / 48,284 (**$89.87\%$ reduction**) |
| **Peak $\mathrm{RF}_2$ (kN)** | 0.736124 ($u_2 = 0.005766\text{ mm}$) | **0.743665** ($u_2 = 0.005874\text{ mm}$) | **0.74582511** ($u_2 = 0.006023\text{ mm}$) |
| **Peak diff vs Method C** | $-1.30\%$ (stalled early) | **$-0.29\%$** ($-0.002160\text{ kN}$) | Reference |
| **Terminal $u_2$ (mm)** | 0.005829 (stalled) | **0.010156** (LPF 1.010) | 0.007047 |
| **Terminal $\mathrm{RF}_2$ (kN)** | 0.600987 (81.64% peak) | **0.000838** (**0.1127% peak**, 99.89% drop) | 0.142298 (19.08% peak; RIKS at $u_2\approx 0.007049$: `0.083783 kN`) |
| **Converged increments / cutbacks** | 109 / 12 | **430** / 53 (483 attempts) | 192 / 12 (204 attempts; 214 `.sta` lines) |
| **Solver wall time (s)** | 5,011.0 s (1.39 h, partial) | **28,601.0 s** (7.94 h, severed) | **791.3 s** (0.22 h, 5 cycles) |
| **Solver CPU time (s)** | 4,990.0 s (partial) | **28,400.0 s** (7.89 h, severed) | **741.0 s** (0.21 h, 5 cycles) |
| **Wall-time ratio (Normal / Method C)** | $6.33\times$ (partial lower bound) | **$36.14\times$** solver wall ($36.20\times$ PBS wall)\* | — |

*\*Endpoint caveat:* The `36.14x` wall-time ratio (`28,601.0 s` vs `791.3 s`, `97.23%` wall-time reduction) compares `1425705` solved all the way to full severance (`u2 = 0.010156 mm`, `RF2 = 0.000838 kN`) against `1425158` solved across 5 cycles to `u2 = 0.007047 mm` (`RF2 = 0.142298 kN`). Even accounting for an additional final-stage cycle in Method C, the $89.87\%$ element reduction (`15,708` vs `155,054` elements) yields more than an order-of-magnitude speedup while bypassing the `N_CAPACITY = 150,000` frozen-UEL limit (`CE8D5EDC`). Furthermore, switching the area-refined normal baseline from `*STATIC` (`1425228`) to `*STATIC, RIKS` (`1425705`) confirms close peak-load parity with Method C (`0.743665` vs `0.745825 kN`, `-0.29%`) and provides the first complete severance curve for the 155,054-element fixed mesh.
