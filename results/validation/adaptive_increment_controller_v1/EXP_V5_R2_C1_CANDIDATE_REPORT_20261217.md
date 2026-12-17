# EXP_V5_R2 (`C^1` Regime-B) Obstacle Candidate & Case 2 V4 Pilot Packages (Offline, 0 Live Edits, 0 PBS)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Prior Review**: `HND-C22R-ADAPTINC-ENTRYQ-20261217-013` (`APPROVE / CONTINUE`)
- **Model**: `Gemini 4 Hydrogen (High)`
- **Cluster / Live State**: `0` live controller edits; `0` new PBS submitted; `0` active cluster jobs.

## 1. Empirical Kernel Selection (`PDAS+C1` vs pure `C1` Regime B)

In `sweep_pdas_rel.py`, hysteresis-guarded `PDAS+C1` failed on 3 of 4 sweeps under `LS=True` (`s1:FAIL(it=25)` at `rel=1e-8/eps=1e-7`, `rel=1e-7/eps=1e-7`, and `rel=1e-7/eps=1e-8`; borderline `24` iters at `rel=1e-8/eps=1e-8`). On the real `2,906`-element mesh multi-increment hold benchmark (`test_multi_inc_hold_r2.py`), `R1_orig` failed on `s1` for both `LS=False` (`R=8.7e2`) and `LS=True` (`R=5.6`), `R2_PDAS_act0_eps1e7` failed on `LS=True` (`s1:FAIL(it=25,R=2.0e-07)`), while pure **`R2_C1_eps1e7`** passed `3/3` consecutive hold increments under both `LS=False` (`it=14/14/17`) and `LS=True` (`it=15/18/14`). Pure **$C^1$ quadratic-linear Regime (B)** (`EPS_REG = 1.0D-7`, `RHO_L = RHO_U = 1.0D8`, consistent tangent `DP_V / DP_U`, zero mid-increment `ACT_L` switching) preserves Abaqus increment-level Newton consistency across both `LS=False` and `LS=True` with minimal surgical scope.

## 2. Minimal Fortran Refinement (`EXP_V5_R2`)

- **File**: `f42_mixed_uel_committed_obstacle_exp_v5_r2.for` (`3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`)
- **Self-anchor (`IA6_ANCHOR`)**: `22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111`
- **Patch**: [`f42_exp_v5_r1_to_r2.patch`](controller_exp_v5_r2_c2_dc_candidate/patches/f42_exp_v5_r1_to_r2.patch) (`9E48067D...`, `62` unified diff lines strictly inside `SUBROUTINE IENFORCE` and `SUBROUTINE IA6_ANCHOR`)
- **Compile Check**: `x86_64-w64-mingw32-gfortran.exe -O2 -c` passed with `0` errors.
- **Preserved**: `EXP_V5_R1` (`40D3803C...`), frozen `f42_mixed_uel.for` (`CE8D5EDC...`), `A6CBSTATE_v3` snapshot ABI, `ENF_TOL = 3.0D-8`, `UEXTERNALDB`, `UEL`, `ITRIAL_RESET`, `ICOMMIT_NODES`, and Case 2 physics (`Gc=0.0027`, `l0=0.0075`, `E=210`, `nu=0.3`, `k=1e-7`, `*CONTROLS LINE SEARCH=4`).

## 3. Unit Tests (`test_exp_v5_r2_candidate.py`: 5/5 PASSED in 3.72s)

1. `test_c1_continuity_and_consistent_tangent_finite_diff` — verifies $C^0$/$C^1$ continuity across `0` and `EPS_REG` (contrasted against `R1`'s `1e8` jump) and FD consistent tangent relative error `< 1e-6`.
2. `test_smooth_state_regression_parity_vs_r1` — bit-identical (`max abs diff == 0.0`) on active and unconstrained smooth states.
3. `test_reproduces_r1_period2_chatter_and_proves_r2_resolution` — reproduces persistent `R1` period-2 chatter (`LS=False` and `LS=True`) on a Case-2-scale crack-tip Q4 patch and proves `R2` converges across 3 consecutive hold steps for both `LS=False` and `LS=True` with `gap >= -ENF_TOL` and `KKT <= 1e-6`.
4. `test_exp_v5_r2_fortran_minimal_diff_physics_abi_and_gfortran` — verifies minimal `.for` & `.inp` diffs, ABI/physics preservation, recomputed `IA6_ANCHOR`, and `gfortran -c`.
5. `test_case2_v4_packages_candidate_and_stage2_roundtrip` — verifies `live_controller_modified=false`, `0` PBS, 4-file Stage-1 DC candidate hashes/AST/`Submit-Mode1Batch`/`Invoke-GuardedSsh`, DC+SOLVE manifest/obstacle/PBS closures, and offline Stage-2 promoter roundtrip.

## 4. Case 2 V4 Pilot Packages (`entryq -> shortq`)

- **Stage-1 DC**: `PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC` (`1h`, `entryq`, manifest `D6437F7D7E61...`, PBS `1CAFFE58...`, deck `67E4331A...`)
- **Offline Stage-2 SOLVE**: `PK_C2_C00_EXP5R2_DONOR_V4_EQ` (`2h`, `entryq`, manifest `8C072E3D60C1...`, PBS `CF3D3A30...`; unregistered in Stage-1 candidate until DC exits 0 + Stage-2 promoter)
- **4-File Stage-1 Candidate**: [`CANDIDATE_SUMMARY.json`](controller_exp_v5_r2_c2_dc_candidate/CANDIDATE_SUMMARY.json) (`D62C2A8B...`)
