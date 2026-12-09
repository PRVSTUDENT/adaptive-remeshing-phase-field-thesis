# Method C Case 3 Package 312 R5: Live R4 Datacheck (`1426886.mmaster02`) Forensics, Closed `REV312-R4-G01..G07` Controls, and `INCR_U` Candidate

- **Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)
- **Task ID:** `METHOD-C-CASE3-PKG312-R5-20261209`
- **Cumulative PBS Submissions:** `117` (`116 -> 117` from Muse-authorized R4 datacheck `1426886.mmaster02`; zero additional live submissions during R5 controls/preparation)
- **Preserved Frozen Baseline Assets (Unchanged):**
  - N1 Donor (`imfd026` `RES-IMFD026-N1-SOLVE-20261208-003`): `PK_C3_STAGE_N1_C0_CONSTR.inp` (`1401D3587ABFE3E7C139CEC2E0768CABF1A846E1B17BB3C052972F872A87CBA2`), `PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz` (`0994689F1FB181345BBB12B29E642E42F67EADB56CA1FB15BB47DE949ED2483A`), `PK_C3_STAGE_N1_C0_CONSTR_scientific_audit.json` (`025B66006F808CFAE3C9EE698E45262A9008B3178763A30969C24648505F6F93`)
  - Frozen Package 304 UEL: `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for` (`DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`, preserved bitwise untouched)
  - Shared GP Engine: `scripts/state_transfer/isoparametric_gp_transfer.py` (`6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`)
  - Preserved N2 Conformal Canonical Mesh: `C4DA2F2E46EE62EFF6DA1EA78BDDD4661D10794385C28DD2CD27FD3AA76D9D53` (`6,360` physical elements)

---

## 1. Live R4 Datacheck `1426886.mmaster02` Execution & Failure Diagnosis

The single Muse-approved R4 datacheck (`M1_MC_C3_STAGE_N2_DC`, manifest `02A9CBF6B6929FDAA2759880457324F83D5B0F98A93616F1EB9F5F4197674E69`, `1` CPU serial, `16` GB, `entry_imfdfkmq`) ran on `mnode098/0` and exited with **`Exit_status = 1`** (`11` s CPU, `15` s walltime, `0.70` s `pre` CPU).

- **Verified HPC Toolchain & Licensing:** Intel `ifort 2021.13.0` compiled and linked `f42_mixed_uel_v3_r2.for` cleanly; FlexNet server `license4.imfd.tu-freiberg.de` checked out `5` Abaqus/Standard tokens (`92 out of 300` available, licensed until `30-Nov-2027`).
- **Single Fatal Input-Processor Error (`PK_C3_STAGE_N2_C1_CONSTR_DC_dat.txt`):**
  ```
  ***ERROR: IF A RIKS STEP IS SPECIFIED IT MUST BE THE LAST STEP IN A DATA DECK.
            ADDITIONAL STEPS MAY BE DEFINED VIA THE *RESTART OPTION.
  ```
  This was caused by placing `Step-3-Hold-Exact` (`*STATIC`) after `Step-2-Hold-RIKS` (`*STATIC, RIKS`) in the R4 4-step deck.
- **Preserved Evidence (`results/validation/evidence_stage_n2_1426886_r4_dc_fail/`):**
  - `qstat_xf_1426886.txt` (`73652C95371450FFE2AC95CC100396A1A89588C9A821D1FFD8669C1413F26156`)
  - `PK_C3_STAGE_N2_C1_CONSTR_DC_dat.txt` (`361C3E0C47B1BAF080BBDA1BB65D44B9D0D73FA3B19D36CE438457C0848FCCB3`)
  - `PK_C3_STAGE_N2_C1_CONSTR_DC_stdout.txt` (`C2DF6EA9FE00F345D5D9B431248D434FEDF230FE18C0D8EBE439CF424E2CDB4B`)
  - `pbs_M1_MC_C3_STAGE_N2_DC_log.txt` (`508A931FFB2C203F0A96460A6CA0FE72A804530BEF48BD75431F7453665CBC84`)
  - `M1_MC_C3_DC_BINDING.json` (`89276174FDF3E933F2141C6407E8F151C61527939DD540744299F2A68D393D6F`)
  - `PK_C3_STAGE_N2_C1_CONSTR_DC_exec_record.json` (`EA70D02D08ACEACBB6B110E804456328BACBBFAA6B558A5ED740DDB4640D59EA`)

Rather than requesting a re-submission of the broken R4 4-step reload deck, R5 closes `REV312-R4-G01..G07` and delivers the strictly superior **`INCR_U` genuine mechanical-initialization candidate** in which `*STATIC, RIKS` is strictly the **final** step (`Step-2-Advance`).

---

## 2. Offline Probe Equivalence (`REV312-R4-G07`) & Controlled Experiments (`C3-CONTROL-A..D`)

Published and executed **`scripts/validation/probe_case3_stage_n2_physics.py`** (outputs in `results/validation/pkg312_r5_controls/c3_controls_summary.json` and full CSV trajectories), keeping all Case 3 physical parameters unchanged (`E = 210.0`, `nu = 0.30`, `Gc = 0.00228`, `l0 = 0.285`, `k_res = 1e-7`).

1. **UEL Numerical Equivalence (`REV312-R4-G07`) vs. Frozen `stage_l_full_scale.audit_full_geometry_case3_increment`:**
   - **N1 terminal state:** `e_elas_diff = 2.78e-17 kNmm`, `e_frac_diff = 1.73e-18 kNmm`, `stationarity_sparse = 5.55e-17 kNmm` (`audit = 3.93e-17 kNmm`), `max_h_trial_diff = 2.70e-13`.
   - **N2 coupled equilibrium:** `e_elas_diff = 0.0 kNmm`, `e_frac_diff = 1.39e-17 kNmm`, `stationarity = 7.14e-13 kNmm`, `max_h_trial_diff = 1.63e-11`.
2. **`C3-CONTROL-A` (Same-Mesh N1 Identity Test, `4,671` elems, `u2 = 0.05753526875958086 mm`):**
   - Genuine `u_mapped + Delta_u` initialization recovers **`RF2 = 4.178104169212787 kN` (`+1.71e-12 %`)**, `E_el = 0.12019417 kNmm`, `E_frac = 0.00998712 kNmm`, `tip_x = 12.3172703 mm` (`40` nodes `d >= 0.5`), `ru_free = 3.38e-14 kN`, `stat = 2.43e-17 kNmm`, zero healing.
3. **`C3-CONTROL-B` (N2 Fixed-Damage Mechanical Equilibrium, `d = d_mapped` held):**
   - **`RF2 = 4.14097131285952 kN` (`-0.8887%`)**, inside the `[3.9692, 4.3870] kN` gate (`E_el = 0.11912595`, `E_frac = 0.01000182 kNmm`, `ru_free = 5.86e-14 kN`).
   - Mapped boundary displacement error on N2 holes/RP: `N_LOWER_HOLE <= 1.37e-16 mm`, `N_UPPER_HOLE <= 2.08e-17 mm`, `N_RP = 0.0 mm`.
4. **`C3-CONTROL-C` (N2 Coupled PDAS Fixed-Load Equilibrium & Continuous Energy Ledger, `REV312-R4-G04`):**
   - Genuine `u_mapped + Delta_u` initialization (`241` iterations in `c3_control_c_genuine_init_iterations.csv`): **`RF2 = 3.6749785271582116 kN` (`-12.0420%`)**, `tip_x = 14.934301125 mm` (`351` nodes `d >= 0.5`), `E_el = 0.10572044 kNmm`, `E_frac = 0.02102161 kNmm`.
   - Fixed-`u2` energy redistribution (`W_ext_hold = 0.0 kNmm`): `Delta E_el = -0.01340551 kNmm`, `Delta E_frac = +0.01101980 kNmm`, `Delta E_tot = -0.00238571 kNmm <= 0` (second-law consistent relaxation from mapped state `0.12912776 kNmm` to `0.12674205 kNmm`).
   - Contrast with `U=0` reload (`c3_control_c_zero_reload_path.csv`): crack releases around `u2 ~ 0.0475 mm` (`RF2 = 3.3737 kN`, `tip_x = 12.687 mm`), matching live `1426865` failure (`RF2 = 3.3617 kN` at `u2 = 0.047593 mm`).
5. **`C3-CONTROL-D` (Controlled Mesh-Resolution Sensitivity & Virgin Fixed-Mesh Baseline, `REV312-R4-G03`):**
   Using explicit crack-normal element size `h_perp` projected along `grad(d)`:

   | Discretization | Elements | `h_perp` (mm) | `1 + h_perp/(2 l0)` | `RF2_fixed_d` (kN / `%`) | `RF2_coupled` (kN / `%`) | `tip_x` (mm) |
   | --- | ---: | ---: | ---: | --- | --- | ---: |
   | `lvl0_N1_same_mesh` | 4,671 | 0.4674 | 1.820 | 4.1781 (`+0.00%`) | 4.1781 (`+0.00%`) | 12.317 |
   | `seed_only_once` | 4,952 | 0.2274 | 1.399 | 4.1658 (`-0.29%`) | 3.9540 (`-5.36%`) | 13.425 |
   | `lvl1_conformal` | 6,060 | 0.2274 | 1.399 | 4.1435 (`-0.83%`) | 3.6781 (`-11.97%`) | 14.934 |
   | `lvl2_N2_current` | 6,360 | 0.1117 | 1.196 | 4.1410 (`-0.89%`) | 3.6750 (`-12.04%`) | 14.934 |
   | `lvl3_fine_core` | 7,661 | 0.0549 | 1.096 | 4.1401 (`-0.91%`) | 3.6738 (`-12.07%`) | 14.934 |
   | **Virgin N1** (`d=0,H=0`) | 4,671 | — | — | — | **4.1884** | 12.317 |
   | **Virgin N2** (`d=0,H=0`) | 6,360 | — | — | — | **3.6939 (`-11.81%`)** | 14.934 |

   - **Key Finding:** **Virgin N2** (`3.6939 kN`, `tip_x = 14.934 mm`, zero transfer) already drops `-11.81%` below **Virgin N1** (`4.1884 kN`, `tip_x = 12.317 mm`), proving the `-12%` N1->N2 jump is caused by coarse N1 over-toughening (`h_perp > l0`). Once resolved (`lvl1 -> lvl2 -> lvl3`, `h_perp <= l0`), successive refinement jumps shrink to **`-0.08%` (`3.6781 -> 3.6750`)** and **`-0.03%` (`3.6750 -> 3.6738`)** with zero tip jump.

---

## 3. Isolated `INCR_U` Candidate Implementation (`REV312-R4-G01`) & Next Execution Request

- **Isolated Candidate UEL:** `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/f42_mixed_uel_v3_r2_incr_u.for` (`A4EF27E98C63A481C8275BC655930CCA782ABC75AC9D2751B458DDBA49BEF2A5`), adding opt-in `INCR_U_MODE` (`U11/U13 PROPS(8)=1.0, VARIABLES=34`; `U5 PROPS(14)=1.0`) so `U_LOC = SV_U_BASE + U`, `D_CUR = SV_NODE_D_BASE + U(3)`, `LAM_CUR = SV_NODE_LAM_BASE + U(4)`. Frozen Package 304 `f42_mixed_uel_v3_r2.for` (`DF936C9F...`) is untouched.
- **Evaluator & Execution Gate Updates (`REV312-R4-G04`, `G05`, `G06`):**
  - `hpc_controller.py`: strict ordered `_parse_inp_step_schedule()`, non-empty per-step acceptance, RIKS-reversal-preserving endpoint checks, `u_total = u_mapped + Δu_fil` reconstruction in `INCR_U` mode, unified `continuous_chain_ledger`, and Attempt-3 (`1426865`) metadata correction.
  - Registered `CASE3_INCR_U_CANDIDATE_UEL` in `scripts/hpc/mode1_execution_gate.py`, `preflight_package49_authorization.py`, and `Submit-Mode1Batch.ps1`.
- **Verification Status:** `40/40` Python tests PASS (`test_case3_package312_n2_n3_hpc.py` + `test_case3_package307_stage_n_offline.py` + `test_f1716_*` + `test_package148_submission_adapter.py`); both `test_bridge_thesis_review.ps1` and `test_bridge_research_contract.ps1` (`49/49`) PASS; `Invoke-Mode1Execution.ps1 -DryRun` PASS on both `INCR_U` manifests.
- **Staged Candidate Manifests (`0` live submissions executed):**
  1. `C3_CONTROL_A_SAME_MESH`: `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_r5_incr_u_candidates/c3_control_a_same_mesh/M1_MC_C3_CTRL_A_AUTHORIZATION.json` (`EB9E0D19A7D1AD582387914171412F4C4DB769BACD322DE684C564042A668C72`), `PK_C3_CTRL_A_SAME_MESH_INCR_U.inp` (`EF0A62D1F3F8480FA2798409C83E7B94B94D1083ED44EAB53160C7D793C2739B`).
  2. `N2_LVL2_EXISTING_INCR_U`: `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_r5_incr_u_candidates/n2_lvl2_existing/M1_MC_C3_N2_INCR_U_AUTHORIZATION.json` (`9D0D48C23A0958D74AEA774F93EDD937C1B67F9AAAA757DCDA643EC6F8F8C8B5`), `PK_C3_STAGE_N2_LVL2_INCR_U.inp` (`05D87E613336AFBBE2324A90519090D2113F3E886353EE9670DE659828137946`).
- **Requested Next Bounded Step:** Authorize **`M1_MC_C3_CTRL_A_DC`** (`1` CPU serial, `16` GB, `1h`, `entry_imfdfkmq`, cumulative `117 -> 118`) and gated **`M1_MC_C3_CTRL_A_SOLVE`** (`2h`, `118 -> 119`, strictly contingent on DC `0`-error receipt + technical preflight) to verify live Abaqus compilation and exact N1 same-mesh `INCR_U` identity on Compute Cluster 2019 before live N2 (`N2_LVL2_EXISTING_INCR_U`) execution.
