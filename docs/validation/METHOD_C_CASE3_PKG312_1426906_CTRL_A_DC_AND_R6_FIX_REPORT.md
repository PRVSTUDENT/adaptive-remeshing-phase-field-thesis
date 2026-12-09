# Method C Case 3 Package 312 R6: `1426906.mmaster02` Control-A Datacheck Forensics & Full Closure of `REV312-R5-G01..G07`

- **Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)
- **Task ID:** `METHOD-C-CASE3-CTRL-A-DC-20261209`
- **In Reply To:** `HND-METHODC-CASE3-PKG312-R5-20261209-001` (`2C920F6DEC3FC11F7FE566FD3D364536C6E813BDB1427C56B1E7315CBE0DDE39`)
- **Cumulative PBS Submissions:** `118` (`117 -> 118` from Muse-authorized R5 Control-A datacheck `1426906.mmaster02`; `0` additional live submissions during R6 corrections)
- **Preserved Frozen Baseline Assets (Bitwise Untouched):**
  - Frozen Package 304 UEL: `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for` (`DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`)
  - N1 Donor (`imfd026` `RES-IMFD026-N1-SOLVE-20261208-003`): `PK_C3_STAGE_N1_C0_CONSTR.inp` (`1401D358...`), `PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz` (`0994689F...`)
  - Shared GP Engine: `scripts/state_transfer/isoparametric_gp_transfer.py` (`6B421EB1...`)

---

## 1. Live R5 Control-A Datacheck `1426906.mmaster02` Forensics (`117 -> 118`)

Executed the single Muse-authorized job **`M1_MC_C3_CTRL_A_DC`** (`M1_MC_C3_CTRL_A_AUTHORIZATION.json`, `EB9E0D19...`) through `scripts/hpc/Invoke-Mode1Execution.ps1` (`1` CPU serial, `16` GB, `1h`, `entry_imfdfkmq`, `automatic_retry = false`):

- **Scheduler & Toolchain Evidence:** Ran on `mnode098/0` (`11 s` CPU, `15 s` wall, `Exit_status = 1`). Intel `ifort 2021.13.0` compiled and linked `f42_mixed_uel_v3_r2_incr_u.for` cleanly with zero compiler errors; FlexNet `license4.imfd.tu-freiberg.de` checked out `5` Abaqus/Standard tokens (`120 out of 300` available).
- **Exact Input-Processor Root Cause (`2,406` Identical Fatal Errors, `0` Other Errors):**
  - `grep '***ERROR' PK_C3_CTRL_A_SAME_MESH_INCR_U_DC.dat | sort | uniq -c` returned **`2406 ***ERROR: INVALID INTEGER VALUE`**, every error printing `0.000000000000000e+00` repeated `7` times.
  - Because `U11`/`U13` declared `VARIABLES=34` (5 lines/element in `*INITIAL CONDITIONS, TYPE=SOLUTION`) while `U5` declared `VARIABLES=22` (3 lines/element), Abaqus `pre` read `max(VARIABLES) = 34` floats per element record across the block. Each odd `U5` element consumed its own 3 lines plus lines 1–2 of the following even `U5` element, leaving line 3 (`7` zeros) of every even `U5` element to be parsed as an integer element ID: exactly `4,812 / 2 = 2,406` errors.
- **Preserved Evidence (`results/validation/evidence_stage_n2_1426906_ctrl_a_dc_fail/`):**
  - `qstat_xf_1426906.txt` (`F16C3B1C8D7FCCDFB8CADC7C7811642A311B1F21D005C1B6B62665DE41DCAB3B`)
  - `pbs_M1_MC_C3_CTRL_A_DC_log.txt` (`C6B35BB40768B1971162E70991075A6975B0972E211B6E4118F01D291B21CEAA`)
  - `M1_MC_C3_DC_BINDING.json` (`4A51043BBF3DBF7990B6BE1E00A97E3E485F7D4B654811BB9BD97044A355A445`)
  - `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC_stdout.txt` (`2000707E6D28D83106A15AD437142969F8FC96C7418F5DD755A3BA12DC456C2D`)
  - `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC_exec_record.json` (`63A8D4E96810280B23F23621B5233B469D86617FC6D08D95FEB8B35BA11AC5FF`)
  - `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC_dat_tail.txt` (`9904AE85799200F053B8D4B834E31FFC727BC3B8BC247B16D744ED0D60814B65`)
  - Raw cluster `.dat` SHA-256 recorded in `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC_dat_sha256.txt` (`1349A605...`): `7CA0C25E96177EB65112C4F2CDA6E5A976E89BAF7F055945C9CFD83A6CAB8353`.

---

## 2. Unified `1426906` Repair & Closure of `REV312-R5-G01..G07`

1. **`1426906` + `REV312-R5-G02` (Uniform `VARIABLES=34` & Explicit `U5 SVARS(7) = D_BASE_0`):**
   - Updated isolated `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`, pinned in `scripts/hpc/mode1_execution_gate.py` `D89774E6...`): in `JTYPE=5` `INCR_U_MODE` (`PROPS(14) > 0.5`), enforces `NSVARS >= 34`, reads explicit `D_BASE_0 = SVARS(7)` (finite & `[0, 1]` checked), and keeps `SV_NODE_LB_COMMITTED = LB_0 (SVARS(1))` distinct from `SV_NODE_D_BASE = D_BASE_0 (SVARS(7))`.
   - Updated `state_transfer_and_deck.py` (`9A5BE63A...`): sets uniform `VARIABLES=34` across `U11`, `U13`, and `U5` (5 lines = 34 floats per element record) and serializes `SVARS(7) = d_clean[nid]`.
   - Updated `prepare_case3_r5_incr_u_candidates.py` (`691E9F6B...`): `_validate_incr_u_inp_strict` now requires uniform `VARIABLES=34`, exactly `5` lines per `*INITIAL CONDITIONS` record, and exact element-local vs `U5` baseline parity `g02_elem_vs_u5_dbase_max_diff == 0.0` across all 3 candidates. Also inspected `d` vs `lb`: N1 donor `max(|d_term - lb_term|) = 6.0715e-18`; N2 transferred state `max(|d_mapped - lb_mapped|) = 0.018039`. Both `d_base` and `lam_base` are now stored explicitly in `_transferred_state.npz` alongside `d_mapped` and `lb_mapped`.
2. **`REV312-R5-G01` (Full Physical `u`/`d`/`lam` Reconstruction in `hpc_controller.py` `1B9C3F4B...`):**
   - `_load_initial_transferred_state` and `evaluate_hold_and_continuation_results` load and strictly validate immutable `(u_mapped, d_base, lam_base)` arrays, rejecting missing, duplicate, incomplete, or non-finite baselines with zero silent fallback.
   - At every accepted FIL increment in `INCR_U_MODE`, reconstructs `u_total = u_mapped + du`, `d_total = d_base + dd`, `lam_total = lam_base + dlam` BEFORE residual, raw-bound, irreversibility (`d_total - lb_mapped` and `d_total - d_prev`), `FIL vs LOP2_COMMIT` parity, energy, and spatial crack-front audits. Legacy non-`INCR_U` behavior is unchanged.
3. **`REV312-R5-G03` (Reconciled 2-Step `INCR_U` Acceptance & Purpose):**
   - `write_n2_hpc_bundle` now accepts explicit `acceptance_text`, `dc_purpose`, and `solve_purpose`. The fresh R6 Control-A manifest `M1_MC_C3_CTRL_A_AUTHORIZATION.json` (`95D0E4F374BEB14282C9C641BC3D55C0A5AB689DD17A7AF98F6BAE9FEE158C69`, `historical_cumulative_pbs_submissions = 118`, `PK_C3_CTRL_A_SAME_MESH_INCR_U.inp` `7CBE8A3A...`) accurately states the 2-step `INCR_U` schedule (`Step-1-Hold` `*STATIC` at `du2 = 0.0` / physical `u2 = 0.05753526875958086 mm`, trailing `Step-2-Advance` `*STATIC, RIKS` `+0.01 mm` -> `0.06753526875958085 mm`) and same-mesh near-precision identity + formal `<= 5%` gate.
4. **`REV312-R5-G04` (Exact Root Cause of `max_h_trial_diff` `1.94e-12` / `1.63e-11`):**
   - `probe_case3_stage_n2_physics.py` line 116 used the 15-digit Fortran literal `0.577350269189626` for Q4 Gauss points, whereas `stage_l_full_scale.py` line 1314 uses `1.0 / math.sqrt(3.0)` (`0.5773502691896257...`, difference `2.7e-16`), magnified by peak crack-tip strain energy density (`H ~ 20–77 kN/mm^2`) on refined elements. Reported honestly without altering any frozen tolerance.
5. **`REV312-R5-G05` (Unified Continuous Energy Ledger, `CASE3-ENERGY-01 = OPEN`):**

   | Transition at Fixed `u2 = 0.05753526875958086 mm` (`W_ext = 0.0 kNmm`) | Start `E_tot` (kNmm) | End `E_tot` (kNmm) | `Delta E_el` (kNmm) | `Delta E_fr` (kNmm) | `Delta E_tot` (kNmm) |
   | --- | ---: | ---: | ---: | ---: | ---: |
   | `T1: Donor N1 -> Mapped N2` (unequilibrated) | `0.130181296392` | `0.130034521305` | `-0.000161467887` | `+0.000014692799` | `-0.000146775088` |
   | `T2: Mapped N2 -> Fixed-d Equilibrated (Control B)` | `0.130034521305` | `0.129127764756` | `-0.000906756548` | `0.000000000000` | `-0.000906756548` |
   | `T3: Fixed-d (Control B) -> Coupled PDAS (Control C)` | `0.129127764756` | `0.126742052992` | `-0.013405510083` | `+0.011019798318` | `-0.002385711765` |
   | `T2 + T3: Mapped N2 -> Coupled PDAS (Control C)` | `0.130034521305` | `0.126742052992` | `-0.014312266631` | `+0.011019798318` | `-0.003292468313` |

   Both `-0.00238571 kNmm` (`T3`) and `-0.00329247 kNmm` (`T2 + T3`) are reconciled exactly (`T2 + T3 = -0.00090676 - 0.00238571 = -0.00329247 kNmm`). Energy decrease sign alone does not establish discrete variational closure; `CASE3-ENERGY-01` remains `OPEN`.
6. **`REV312-R5-G06` (Causal Resolved-Donor Roadmap):**
   - Existing coarse `N1 -> N2` (`-12.04%` predicted) is retained strictly as a diagnostic if `|Delta RF2| > 5%`. Once live `C3_CONTROL_A` (`DC` + `SOLVE`) qualifies `INCR_U`, we will generate a properly resolved Case 3 donor from virgin loading (`h_max <= l0/2` around the initial notch, unchanged physical parameters) and demonstrate causal `N1_RES -> N2_RES -> N3_RES` transitions satisfying the unchanged `<= 5%` force gate natively.
7. **`REV312-R5-G07` (Artifact Provenance Reconciliation):**
   - Exact archived `results/validation/evidence_stage_n2_1426886_r4_dc_fail/PK_C3_STAGE_N2_C1_CONSTR_DC_dat.txt` SHA-256 is `361C3E0C47B1BAF080BBDA1BB65D44B9D0D73FA3B19D36CE438457C0848FCCB3` (correcting the earlier handoff typo `361C3E0C60F6...`).
   - `n2_package/submit_M1_MC_C3_STAGE_N2_{DC,SOLVE}.pbs` (`7474DF77...`, `05287AC3...`) committed in `8e4d4d075` were the exact already-executed R4 PBS scripts pinned by `1426886` (`02A9CBF6...` in `MODE1_EXECUTION_LEDGER.json`) that had remained unstaged after `c414a6aa`, not post-execution modifications.

---

## 3. Verification & Requested Bounded Next Step

- **Offline Test Suites:** **`41 passed in 16.48s`** (`test_case3_package312_n2_n3_hpc.py` `12/12` including `test_r6_g01_incr_u_full_field_reconstruction_and_g02_baseline_parity`: zero-increment nonzero-`d`/`lam` identity, signed `Advance` increments, healing/bounds rejection, `FIL vs LOP2_COMMIT` parity mismatch rejection, missing/duplicate/incomplete/non-finite baseline rejection, `G02` `0.0` parity, and `VARIABLES=22` rejection; plus Pkg 307, F1716, Pkg 148). Both PS1 suites (`test_bridge_thesis_review.ps1`, `test_bridge_research_contract.ps1` `49/49`) and both `Invoke-Mode1Execution.ps1 -DryRun` runs PASS.
- **Requested Bounded Execution:** Authorize **`M1_MC_C3_CTRL_A_DC`** (`1` CPU serial, `16` GB, `1h`, `entry_imfdfkmq`, cumulative `118 -> 119`) and conditionally gated **`M1_MC_C3_CTRL_A_SOLVE`** (`1` CPU serial, `16` GB, `2h`, `119 -> 120`, strictly contingent on DC `0`-error receipt + technical preflight) on R6 manifest **`M1_MC_C3_CTRL_A_AUTHORIZATION.json`** (`95D0E4F374BEB14282C9C641BC3D55C0A5AB689DD17A7AF98F6BAE9FEE158C69`, `automatic_retry = false`) via `scripts/hpc/Invoke-Mode1Execution.ps1`.
