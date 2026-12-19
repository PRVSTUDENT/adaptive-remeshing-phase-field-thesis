# Donor-Refinement & Path-Ahead Verification Package Prep (`DONOR_REFINEMENT_VERIFICATION_PREP_V1`, 0 HPC)

- **Status**: **`OFFLINE_PREP_ONLY_DO_NOT_SUBMIT`** (submission requires framework validation + explicit owner go).
- **Model**: `Gemini Helium (High)`
- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **HPC submissions**: **`0`** (zero cluster uploads, zero live trust-root edits).
- **UEL**: `f42_mixed_uel_committed_obstacle_exp_v5_r2.for` (`3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`); frozen baseline (`CE8D5EDC...`) untouched.
- **Master goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN**).

## 1. Case 1 Refined-Donor Verification Package (`P0_case1_c00_exp5_r2_donor_v8_h05_entryq`)

- **Builder**: `results/validation/adaptive_increment_controller_v1/build_c1_donor_v8_h05_offline.py`
- **Hypothesis tested**: Case 1 `+30.22%` peak overshoot vs complete Normal `1430160` (`0.793233 kN`) arose from coarse donor notch spacing (`h/l0 = 2.860`, only 4 el in `r = 3 l0`, already `+12.77%` above Normal peak pre-C01) locking in delayed nucleation.
- **Design (no future crack corridor)**:
  - Iterative conforming red-green Q4+T3 refinement of the Case 1 V7 donor (`2,906` el) inside a symmetric initial notch-tip band (`x in [0.50, 0.53], y in [0.475, 0.525]`) until **`h_mean <= l0/2 = 0.00375 mm`**.
  - **Result**: **`3,367` el** (`3,051 Q4 + 316 T3`, `3,335` nodes — `8.9×` smaller than Normal `30,056` el), `0` hanging ties, `0` T-junctions, `50` exact duplicated slit-flank nodes, `min_q4_jacobian = 1.17e-6 > 0`.
  - **Ahead-of-tip ROI (`x >= 0.50, r <= 3 l0 = 0.0225 mm`)**: `124` elements (was `4`), `h_mean_median = 0.002612 mm` (`h/l0 = 0.3482`, BFM `Gc_eff/Gc = 1.1741`), `h_mean_max = 0.003053 mm` (`h/l0 = 0.4071 <= 0.50`). Wake-side slit elements (`x < 0.50`) intentionally kept unsplit to avoid zero-thickness slit T-junctions.
  - **Identical physics/schedule/UEL**: `E=210 GPa, nu=0.3, Gc=0.0027 kN/mm, l0=0.0075 mm, k=1e-7`, `RAMP_HOLD_C1_V6` (`u2_hold = 0.008600 mm`, `dt = 0.002`, `LINE SEARCH = 4`), `FRESH` `A6CBSTATE_v3` contracts, `max_submissions = 0`.
  - **Early trigger & success criterion**: Select causal donor prefix at **`max_d ~ 0.30`** (pre-peak, below `u2 = 0.006245 mm`), execute identical conforming Method C cycles + `ROLLBACK-ON-GATE-BREACH` (`|hold RF2| <= 5%`, `healing == 0`). **PASS if peak `RF2` lies within `±5%` of Normal `0.793233 kN` (`[0.753571, 0.832894] kN`)**.

## 2. Case 3 Path-Ahead Refinement Variant (`P3_case3_c04_exp5_r2_pathahead_h05_entryq`)

- **Trigger module**: `results/validation/adaptive_increment_controller_v1/path_ahead_refinement_trigger.py` (coordinate-free, strictly causal `uses_future_frames = False`).
- **Builder**: `results/validation/adaptive_increment_controller_v1/build_c3_pathahead_h05_offline.py`
- **Hypothesis tested**: Case 3 `C06L` `+26.86%` peak overshoot arose from the crack tip escaping its ultra-fine notch-tip pocket (`h/l0 = 0.131`) into coarse unremeshed mid-path elements (`h/l0 = 2.09–2.64`) during the single-mesh `u2 = 0.0522 -> 0.300 mm` jump.
- **Causal rule (`lookahead_l0 = 4.0`, `h/l0_limit = 0.50`, `d_front = 0.20`, `d_max_intact = 0.45`, `exclude_bc_rings = 10`)**:
  - From strictly causal `C3_C04` terminal (`1430221.mmaster02` Step-2 Inc-120, `u2 = 0.052235 mm`, `13,524` el — exact fork point of `C06L`).
  - **Before**: `should_remesh = True`, **`137`** coarse intact elements in lookahead (`max h/l0 = 1.5265`).
  - **3 conforming passes (`137 -> 171 -> 6`)**: **`15,320` el** (`8,442 Q4 + 6,878 T3`, `12,293` nodes), `0` hanging ties, `0` T-junctions, `3/3` circular holes untouched, `min_q4_jacobian = 1.83e-4 > 0`.
  - **After flank-aware transfer**: `137 -> 3` remaining coarse lookahead elements (`97.8%` cleared; 3 transition triangles entered `d >= 0.20` after real transfer shifted the front boundary slightly — reported honestly).
  - **Offline re-equilibration checks**:
    - Single-pass: **`converged = true`, `iters = 2`, `RF2 jump = -0.1476%`, `E_el = -0.0945%`, `E_fr = +1.5258%`, `0/0` healing**, `mech_res = 8.53e-14 kN`.
    - 10-inc staggered proxy: **`RF2 jump = -1.4125%`, `E_el = -1.3600%`, `0/0` healing** (well inside `±5%` gate).
  - **Short advance & verified controls**: `Δu2 = +0.010 mm` (`0.052235 -> 0.062235 mm`, `100` incs) + verified `C07D` Step-1 `TIME INCREMENTATION = 60,60,70,80,75,4,100,10`. Both manifests stamped `OFFLINE_PREP_ONLY_DO_NOT_SUBMIT`, `max_submissions = 0`.

## 3. Verification Tests
- New suite `results/validation/adaptive_increment_controller_v1/tests/test_donor_refinement_prep_v1.py`: **`6 passed`** (trigger positive/negative/BC-collar/fallback checks + SHA-256 & safety-flag verification of both offline DC+SOLVE packages + `operation_id <= 64` Fortran guard).
- Full controller suite `results/validation/adaptive_increment_controller_v1/tests`: **`74 passed, 1 skipped (pre-finalization), 18 deselected`** (`0` regressions).
