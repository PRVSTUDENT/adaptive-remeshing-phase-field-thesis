# Hold-Equilibrated Stage-2 SOLVE Execution & Native `G_CKPT_01..06` Audits (`1429499`–`1429501`, 2026-12-17)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Authorizing Bridge Review**: `HND-C22R-ADAPTINC-ENTRYQ-20261217-010` (`APPROVE / CONTINUE`, archived `2A63C43C...`)
- **Stage-2 Deployment Receipt**: `results/validation/adaptive_increment_controller_v1/controller_hold_eq_stage2_candidate/HOLD_EQ_STAGE2_LIVE_DEPLOYMENT_RECEIPT.json` (`2CF8792B...`, 3-file hash-bound deployment verified before/after)
- **Summary JSON**: `results/validation/adaptive_increment_controller_v1/HOLD_EQ_STAGE2_EXECUTION_AND_AUDITS_20261217.json` (`E3238B71BDB7680A0BFCE12BC9DE2BEE93C9B49B61135655234023AC508A51B7`)
- **Model Used**: `Gemini 4 Neon (High)`
- **Cluster Active/Queued Jobs**: `0` (`1429499`–`1429501` all terminal `F`, `Exit_status=1`; `0` retries; protected jobs untouched)
- **Master Goal Status**: `OPEN` (`master_goal_complete=false`)

## 1. Stage-2 SOLVE Execution Outcomes (Once-Only via `Invoke-Mode1Execution.ps1`, Bound to Sealed DC Receipts `1429495`–`1429497`)

All 3 Stage-2 SOLVE packages passed fail-closed `-VerifyOnly` (`datachecks=PASS`, `STAGED_HASHES_VERIFIED_6`) and executed once on `shortq` (`entryq -> shortq`, 1 CPU, 16 GB):

| Package | PBS ID | Bound Stage-1 DC Receipt | Node | Walltime | CPU Time | Mem | Terminal State | Accepted Incs | Checkpoint State (`step_time`, `u2`, `RF2`) |
|---|---|---|---|---|---|---|---|---|---|
| `PK_C1_C00_EXP5R1_DONOR_V6_EQ` | `1429499.mmaster02` | `1429495.mmaster02` (`15057732...`) | `mnode004/5` | `00:07:38` | `00:06:53` | `1.23 GB` | `F`, `Exit_status=1` | `453` (450 ramp + 3 hold) | `t=0.906000`, `u2=0.008600 mm`, `RF2=1.0568863 kN` |
| `PK_C2_C00_EXP5R1_DONOR_V3_EQ` | `1429500.mmaster02` | `1429496.mmaster02` (`FC234833...`) | `mnode008/4` | `00:07:35` | `00:06:42` | `1.26 GB` | `F`, `Exit_status=1` | `455` (450 ramp + 5 hold) | `t=0.906750`, `u2=0.006950 mm`, `RF2=0.71176322 kN` |
| `PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ` | `1429501.mmaster02` | `1429497.mmaster02` (`DD1DE497...`) | `mnode008/5` | `00:11:14` | `00:09:55` | `1.81 GB` | `F`, `Exit_status=1` | `808` (ramp; pre-hold) | `t=0.805531`, `u2=0.006315 mm`, `RF2=0.80382565 kN` |

## 2. Native Unmodified `G_CKPT_01..06` Audit Results (`0/3` Overall Qualified — Major Gate Progress Observed)

Audited via unmodified `results/validation/cross_benchmark_resolution_v2/audit_p0_c1_donor_v4_six_gates.py` (`require_step2=False`, `expected_step=1`, `expected_step_time=1.0`):

| Gate | `1429499` (Case 1 V6) | `1429500` (Case 2 V3) | `1429501` (Case 4 V3) |
|---|---|---|---|
| **Overall** | **`FAIL`** | **`FAIL`** | **`FAIL`** |
| `G_CKPT_01` (Mech. Eq., tol `<=1e-7 kN`) | `FAIL`: `max_free=2.4020e-4 kN`, `glob_rf2=-3.087e-5 kN` | `FAIL`: `max_free=1.0563e-4 kN`, `glob_rf2=-6.924e-7 kN` | `FAIL`: `max_free=7.5139e-5 kN`, `glob_rf2=6.052e-7 kN` |
| `G_CKPT_02` (Phase KKT, tol `<=1e-6 kN*mm`) | **`PASS`**: **`8.7164e-7 kN*mm`**, `0` sign viols, `act_lo=0` | **`PASS`**: **`7.6206e-8 kN*mm`** (`13x` below tol!), `0` sign viols | `FAIL`: `2.1515e-6 kN*mm`, `0` sign viols |
| `G_CKPT_03` (100% Irreversibility & Coverage) | `FAIL`: **`0` DAT/ODB healing viols**, `dat_freq5=True`, `sta=453` vs `odb=454` | `FAIL`: **`0` DAT/ODB healing viols**, `dat_freq5=True`, `sta=455` vs `odb=456` | `FAIL`: **`0` DAT/ODB healing viols**, `dat_freq5=True`, `sta=808` vs `odb=809` |
| `G_CKPT_04` (64-bit Snapshot Provenance) | `FAIL` (`t=0.906 != 1.0` ONLY): `imix8=True`, `receipt=True`, `dat_u3=4.701e-9` (PASS), `odb_sdv2=8.454e-9` (PASS) | `FAIL` (`t=0.90675 != 1.0` ONLY): `imix8=True`, `receipt=True`, `dat_u3=4.996e-9` (PASS), `odb_sdv2=2.360e-8` (PASS) | `FAIL` (`t=0.8055 != 1.0` ONLY): `imix8=True`, `receipt=True`, `dat_u3=4.970e-9` (PASS), `odb_sdv2=7.023e-9` (PASS) |
| `G_CKPT_05` (Causal Trigger `0.50<=max_d<0.95`) | **`PASS`**: **`max_d=0.657293`**, `x_tip=0.500 mm` | **`PASS`**: **`max_d=0.581252`**, `x_tip=0.500 mm` | `FAIL`: `max_d=0.468100` (pre-hold at `u2=0.006315 mm`) |
| `G_CKPT_06` (Incremental Energy Accounting) | `FAIL`: `ramp_inc=1.010e-6`, `hold_cnt=3`, `hold_u2_const=True`, `hold_inc=1.166e-6 kN*mm` | `FAIL`: `ramp_inc=1.181e-6`, `hold_cnt=5`, `hold_u2_const=True`, `hold_inc=3.754e-7 kN*mm` | `FAIL`: `ramp_inc=1.057e-6`, `hold_cnt=0` |
| Audit JSON SHA-256 | `253CC965...2724` | `E702ECA7...8B64` | `A86E8063...5DA8` |

### Key Verified Improvements vs Previous (`1429465`/`1429462`/`1429463`) Runs
1. **`*NODE PRINT, FREQ=1, NSET=N_PHYS` completely eliminated the `FREQ=5` DAT parity gap** on all 3 models (`max_dn_c_vs_dat_u3_diff = 4.70e-9 / 5.00e-9 / 4.97e-9`, `dat_freq5_pass = True`, `0` healing violations across DAT & ODB).
2. **Offline target calibration nailed `G_CKPT_05` on Case 1 (`max_d = 0.6573`) and Case 2 (`max_d = 0.5813`)**, and pushed Case 4 to `max_d = 0.4681` at `u2 = 0.006315 mm` (only `0.000205 mm` shy of its `0.006520 mm` hold target).
3. **Both Case 1 (`1429499`) and Case 2 (`1429500`) PASSED `G_CKPT_02`** (`8.7164e-7` and `7.6206e-8 kN*mm <= 1e-6 kN*mm`, `0` sign violations) during the initial 3–5 hold increments before the Abaqus incrementation abort!

## 3. Proven Root Cause of All 3 `Exit_status=1` Terminations (Direct `.msg` + `EXP_V5_R1` Line 3958 Proof)

None of the 3 runs exhibited physical instability, negative eigenvalues (`0` analysis warnings, `0` negative eigenvalues across all 3 `.msg` files), or mesh breakdown. All 3 aborted with `TOO MANY ATTEMPTS MADE FOR THIS INCREMENT` due to the **exact same numerical interaction** between `EXP_V5_R1` Regime (B) penalty and Abaqus `*CONTROLS, PARAMETERS=LINE SEARCH` (`4`):

1. **Direct `.msg` quantitative proof**:
   - **`1429499` (`Inc 454`, Iter 21)**: `LARGEST RESIDUAL FORCE = 0.594` at `NODE 731 DOF 3`, `LARGEST CORRECTION = -1.486E-09` at `NODE 731 DOF 3`, `LINE SEARCH SCALE FACTOR = 1.000E-04` -> `|R / Δu_3| = 3.997e8 = 4 * RHO_L`.
   - **`1429500` (`Inc 456`, Iter 19)**: `LARGEST RESIDUAL FORCE = 1.76` at `NODE 170 DOF 3`, `LARGEST CORRECTION = -4.395E-09` at `NODE 170 DOF 3`, `LINE SEARCH SCALE FACTOR = 1.000E-04` -> `|R / Δu_3| = 4.005e8 = 4 * RHO_L`.
   - **`1429501` (`Inc 809`, Iter 20–21)**: literal two-cycle oscillation at `NODE 46 DOF 3`: `Δu_3 = -7.295E-09` (`R = 1.46` -> `|R / Δu_3| = 2.001e8 = 2 * RHO_L`) alternating with `Δu_3 = +7.295E-09` (`R = 2.853E-04`), clamped by `LINE SEARCH SCALE FACTOR = 1.000E-04`.
2. **Exact mechanism in `f42_mixed_uel_committed_obstacle_exp_v5_r1.for` (lines 3918–3958, 4025–4038)**:
   - Active-set elimination `ACT_L(nid)=1` (Regime A) is updated only on **accepted** increments.
   - When an inactive node (`ACT_L(nid)=0`) first hits `d < D_LB_N(nid)` during constant-`u2` hold (or elastic unloading near holes in Case 4), Regime (B) activates `RL(I) += RHO_L * (D_LB_N - UL)` and `AL(I,I) += RHO_L` with `RHO_L = 1.0D8` per element (`2e8`–`4e8` nodal sum vs `~1e-3` unconstrained phase stiffness — a `~10^{11}` slope jump across the `C^0` kink `u = d_lb`).
   - With `*CONTROLS, PARAMETERS=LINE SEARCH` (`4`), Abaqus's line search evaluates the directional residual across the `10^{11}` kink, immediately collapses the step to `LINE SEARCH SCALE FACTOR = 1.000E-04`, and traps Newton in a `1e-11`–`7e-9` two-cycle across `u = d_lb` (`210`–`357` wasted line-search evaluations per job) so the increment never converges and `ACT_L(nid)` never latches to `1`.

## 4. Proposed Next Step for Independent Review (Zero Retries Submitted)

- **Primary Deck-Only Hypothesis (`0` UEL change — `EXP_V5_R1` `40D3803C...` preserved bitwise!)**:
  - Test removing `*CONTROLS, PARAMETERS=LINE SEARCH` (disabling Abaqus line search so semismooth Newton takes full `α=1.0` steps across the Regime (B) `C^0` kink `u = d_lb`, allowing `ACT_L(nid)` to latch on the first hold increment and completing all hold increments to `t=1.0`, relaxing `G_CKPT_01` and clearing `G_CKPT_03`/`G_CKPT_04`!).
  - Start with a single bounded pilot (`Case 1 V6` or `Case 2 V3` line-search-off variant, DC -> SOLVE) before scaling to all 3, and only evaluate an `EXP_V5_R2` active-set/penalty refinement if pure full-step Newton without line search still exhibits Regime (B) multi-node active-set cycling.
- **No retries or live edits performed without independent bridge approval.**
