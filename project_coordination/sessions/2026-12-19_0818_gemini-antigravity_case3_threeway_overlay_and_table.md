# Session Report: Case 3 Three-Way Overlay & Cross-Case Method C Severance Table (2026-12-19)

- **Agent / Model**: `gemini-antigravity` (`Gemini Helium (High)`)
- **Session ID**: `2026-12-19_0818_gemini-antigravity_case3_threeway_overlay_and_table`
- **Task ID**: `CASE3_THREEWAY_OVERLAY_AND_SUMMARY_TABLE_20261219`
- **Goal ID**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN** — no `GOAL_COMPLETE`)
- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Prior review reconciled**: `HND-C22R-ADAPTINC-C3SEV-20261219-030` (`APPROVE / CONTINUE`, user-relayed into `project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C3SEV-20261219-030.user-pasted-response.json`; canonical rules & policy SHA-256 verified exact match).
- **New HPC submissions**: **`0`** (read-only `qstat` and lightweight `.dat/.sta/uel_energy_balance.csv` fetch only).

## 1. Case 3 Three-Way $RF_2$–$u_2$ Overlay (`0` HPC)

Generated via `results/validation/adaptive_increment_controller_v1/plot_c3_threeway_overlay.py`:
- **Outputs**:
  - `results/validation/adaptive_increment_controller_v1/figures/fig_c3_threeway_rf2_u2_overlay.png` (visually inspected — clean, zero overlaps)
  - `results/validation/adaptive_increment_controller_v1/figures/fig_c3_threeway_rf2_u2_overlay.pdf`
  - `results/validation/adaptive_increment_controller_v1/C3_THREEWAY_OVERLAY_DATA.csv`
  - `results/validation/adaptive_increment_controller_v1/C3_THREEWAY_OVERLAY_AUDIT_20261219.json`
- **Curves (all plotted from `(0, 0)`)**:
  1. **Normal baseline R3 36h (`1430156.mmaster02`, `220,566` el, cosine ramp + Riks)**: **RUNNING** (`20:55:45 / 36:00:00` in `mediumq`, live snapshot S2 Inc 396). `419` points incl. origin; peak **`4.231911 kN @ u2=0.054705 mm`** (matches prior 12h partial `1429990`), `max_u2=0.055795 mm`, live snap-back end `2.436744 kN @ u2=0.053774 mm`.
  2. **Method A R3 12h (`1430217.mmaster02`, `45,009` el)**: **Wall-limited partial (`Exit 247`, `11:55:12`)**, superseded by queued 168h `longq` `1430273.mmaster02`. `2,033` points incl. origin (exact bitwise `.dat` SHA-256 match `864FAF67...3AC379` with `origin/exp/normal-baselines-20261217` harvest); peak **`4.723666 kN @ u2=0.067481 mm`**, end `0.876910 kN @ u2=0.215052 mm` (`18.56%` own peak).
  3. **Method C R2 causal (`C00–C07D`, `4,671 -> 20,833` el, `1430172 -> 1430277`)**: **SEVERED** (`C07D` Exit 0, hold `-1.4485%`, `0/0` healing, `3/3` holes untouched). `1,450` points incl. origin; peak **`5.368554 kN @ u2=0.086922 mm`** (`C06L` S2 Inc 42), end **`0.138635 kN @ u2=0.450000 mm`** (`3.28%` benchmark partial peak / `2.58%` own peak).
- **Mandatory peak overshoot & reconciliation disclosure**:
  - Method C `C06L` exact peak in `C3_R125_NOLS_FULL_HISTORY.csv` is **`5.3685537 kN @ u2=0.0869221 mm` (`+26.86%` vs `4.231911 kN` benchmark partial peak)**. Earlier prose / `HND-030` cited rounded `5.363 kN (+26.7%)` at `u2=0.0853 mm`; both figures are reconciled transparently. Do **NOT** claim peak accuracy.
  - Formal error metrics vs Normal remain **NOT COMPUTABLE** because `1430156` is still running and Method A `1430217` is wall-limited.
  - Mixed UEL disclosed: Normal/Method A use `EXP_V5_R3` (`0F864933...`, capacity-only from R2 with 50-state parity PASS); Method C uses `EXP_V5_R2` (`3DCE168B...`); frozen baseline `CE8D5EDC...` untouched.

## 2. Cross-Case Method C Severance Summary Table (Cases 1–4)

Generated via `results/validation/adaptive_increment_controller_v1/build_cross_case_severance_table.py`:
- **Outputs**:
  - `results/validation/adaptive_increment_controller_v1/METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.md`
  - `results/validation/adaptive_increment_controller_v1/METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.csv`
  - `results/validation/adaptive_increment_controller_v1/METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.json`
- **Key highlights (PBS walltimes verified directly via `qstat -xf -F json` & cost JSONs)**:
  - **Case 1** (0 holes, `l0=0.0075`): 8 cycles (`C01–C08`), 0 rej, `6,897` el (`0` ties), peak `1.032959 kN` (`+30.22%` vs complete Normal `1430160`), end `0.012030 kN` (`1.16%`), hold `-4.08% to -0.04%`, heal `0/0`, spine SOLVE `48.65 min`, grand PBS `51.65 min`, **ALL 8 PASS**.
  - **Case 2** (1 hole, `l0=0.0075`): 8 cycles (`C01–C04, C05C, C06*, C07, C08`), 2 rej (`C05/C05B`), `3,310` el (`0` ties), peak `0.639831 kN`, end `0.023199 kN` (`3.63%` C03 peak / `4.74%` C07), hold `-12.14% to -0.05%` (excl. C06: `-1.86% to -0.05%`), heal `1/0` (`min_dd=-2.98e-8 < 1e-7 tol`), spine SOLVE `62.07 min`, grand PBS `70.40 min`, **SEVERED w/ pre-protocol C06 breach**.
  - **Case 3** (3 holes w/ pins, `l0=0.285`): 7 spine + off-spine `C05`, 7 rej/failed (`C06A–E, C07-A1, C07C`), `20,833` el (`0` ties), peak `5.368554 kN` (`+26.86%` vs partial benchmark; `+26.7%` rounded HND-030), end `0.138635 kN` (`3.28%` bench / `2.58%` own), hold `-1.45% to -0.05%`, heal `0/0`, `3/3` holes untouched, spine SOLVE `207.17 min`, grand PBS `288.12 min`, **ALL ACCEPTED PASS**.
  - **Case 4** (7 holes, `l0=0.0080`): 6 cycles (`C01–C03, C04B, C05, C06`), 1 rej (`C04-A1`), `8,201` el (`0` ties), causal spine peak `0.748281 kN` (`C01` terminal `0.763440 kN`), end `0.001904 kN` (`0.25%`), hold `-2.71% to -0.20%`, heal `0/0`, `7/7` holes untouched, spine SOLVE `98.37 min`, grand PBS `104.30 min`, **ALL 6 PASS**.
- **Cost scope note**: All PBS walltimes exclude local Python/Gmsh remeshing, state transfer, and offline re-equilibration check time; Cases 1 and 2 also exclude unindexed donor DC walltimes (`~20–30 s` each).

## 3. Peak-Overshoot Discussion Draft & $h/l_0$ Diagnostic (`HND-031 -> HND-032`)
- **`HND-031` (`APPROVE / CONTINUE`, `38s` PAD round-trip)**: Accepted Case 3 three-way overlay (`2d530cbed`) and cross-case severance table.
- **Draft & Figure (commit `fa45abf9e`, `0` new HPC)**:
  - `results/validation/adaptive_increment_controller_v1/THESIS_DISCUSSION_PEAK_OVERSHOOT_20261219.md` (frozen `MA_AdaptiveRemeshing_Report_2026/` untouched).
  - `results/validation/adaptive_increment_controller_v1/figures/fig_peak_overshoot_h_l0_mechanism.{png,pdf}`, `PEAK_OVERSHOOT_H_L0_ANALYSIS_20261219.json`, `PEAK_OVERSHOOT_COMBINED_METRICS_20261219.json`.
  - **Key finding**: Case 3 `C06L` notch tip `(10,70)` is finer than Normal (`h/l0=0.131` vs `0.405`), proving tip resolution alone does not explain `+26.86%`; unremeshed mid-path elements jump to `h/l0=2.089` at `(18,68)` (`+30.34%` BFM vs Normal `0.407`) and `2.642` at `(25,65)` (`+38.87%`). Case 1 donor (`h/l0=2.821`) already exceeded Normal peak by `+12.77%` pre-C01. Case 4 smooth-hole nucleation stayed within `+1.04%` (vs partial Normal) / `+3.08%` (vs complete Method A) despite donor `h/l0=2.408`.
- **Live Read-Only Benchmark Monitor (`08:23 CET`)**: `1430156` (Normal C3 36h) **R** `20:59:46/36h`, `1430043` (Normal C4 36h) **R** `21:33:32/36h`, `1430228` (Normal C2 36h) **R** `13:19:14/36h`, `1430273` (Method A C3 168h `longq`) **Q** (`est. start Sat Dec 19 11:30`).

## 4. Clean Pause (`HND-032`)
- **`HND-C22R-ADAPTINC-PEAKDISC-20261219-032`** returned **`APPROVE / WAIT`** (`36s` PAD round-trip, saved in `HND-C22R-ADAPTINC-PEAKDISC-20261219-032.raw-response.txt`).
- `ACTIVE_SESSION.json` released (`active: false`); zero own active HPC jobs; zero new submissions.
- Resume only when `1430156`, `1430043`, `1430228`, or `1430273` terminates, or on owner directive.
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
