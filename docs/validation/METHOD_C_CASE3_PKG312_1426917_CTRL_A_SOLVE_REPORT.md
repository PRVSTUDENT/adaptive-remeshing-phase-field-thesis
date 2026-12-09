# Method C Case 3 — Live Abaqus 2023 Control-A `INCR_U` Solve (`1426917.mmaster02`) Scientific Verification & Causally Notch-Resolved `N0_RES` Production Donor Proposal

- **Date:** 2026-12-09
- **Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN**)
- **Operation:** `method_c_phase2_transfer_reequilibration` (`F1852_MEASURED_DRIVER`, `METHOD_C_DRIVER`)
- **Cumulative PBS Submissions:** **`120`** (unchanged since authorized `1426917.mmaster02`; `0` additional submissions executed during post-processing or `N0_RES` preparation)
- **Live Cluster Verification:** `mlogin01.cluster` / `mnode098/0` (`abaqus/2023`, `ifort 2021.13.0`, official TU Bergakademie Freiberg `license4.imfd.tu-freiberg.de`)
- **Preserved Frozen Assets (Bitwise Unchanged):**
  - Frozen Package 304 coupled constrained UEL `f42_mixed_uel_v3_r2.for`: `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`
  - Verified N1 donor NPZ `PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz`: `0994689F1FB181345BBB12B29E642E42F67EADB56CA1FB15BB47DE949ED2483A`
  - Verified N1 donor INP `PK_C3_STAGE_N1_C0_CONSTR.inp`: `1401D3587ABFE3E7C139CEC2E0768CABF1A846E1B17BB3C052972F872A87CBA2`
  - Shared GP transfer engine `scripts/state_transfer/isoparametric_gp_transfer.py`: `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`
  - Isolated `INCR_U` UEL `f42_mixed_uel_v3_r2_incr_u.for`: `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`
  - Unchanged Case 3 material constants: $E = 210\;\text{kN/mm}^2$, $\nu = 0.30$, $G_c = 0.00228\;\text{kN/mm}$, $\ell_0 = 0.285\;\text{mm}$, $k_{\text{res}} = 10^{-7}$, thickness $1\;\text{mm}$, plane strain.

---

## 1. Executive Summary

1. **Live Abaqus 2023 Verification of `INCR_U_MODE` (`1426917.mmaster02`, `Exit_status = 0`, `301` Accepted Increments, `0` Cutbacks):**
   Executed the Muse-approved (`HND-METHODC-CASE3-PKG312-DC1426912-REVIEW-20261209-001`, `8B3E8D47...`) bounded same-mesh Control-A solve `M1_MC_C3_CTRL_A_SOLVE` (`1426917.mmaster02`, unchanged manifest `95D0E4F3...`, `119 -> 120`) through `scripts/hpc/Invoke-Mode1Execution.ps1`. The job completed with `Exit_status = 0` (`00:06:33` CPU, `00:06:53` walltime, `2,704,204 KB` RAM on `mnode098/0`) and was audited across all **301 accepted increments** using the unmodified frozen scientific evaluator `hpc_controller.evaluate_hold_and_continuation_results`:
   - **Step-1-Hold Exact Same-Mesh Identity (`1` equilibrium iteration, zero unloading/reloading):** `u2 = 0.05753526875958086 mm` (`err = 0.0 mm`), `RF2 = 4.17810416921272 kN` vs donor `4.178104169212716 kN` (**`+8.503e-14%`**, `3.55e-15 kN`), `E_elastic = 0.12019417 kNmm`, `E_fracture = 0.0099871233 kNmm`, exact `[0, 1]` raw bounds `[2.3886e-26, 1.0]`, all 7 residuals `<= 1.24e-14`, **`hold_gate_passed = True`**.
   - **Step-2-Advance Trailing RIKS Continuation (`300` increments, `0` cutbacks):** Smoothly traversed the Case 3 S-shaped snap-back turnaround (`Inc 151` secondary peak `4.257057 kN` at `u2 = 0.059737 mm`, `Inc 204-215` negative `dLPF`, re-ascending to `u2 = 0.060659 mm`, `RF2 = 4.239242 kN` at `Inc 300`). Every single one of the **301 increments** satisfied all 7 frozen residual gates with 3–7 orders of magnitude margin (`max_free_mech = 9.46e-11 <= 1e-7 kN`, `max_stationarity = 1.47e-10 <= 1e-6 kNmm`, `max_phi = 1.29e-10 <= 1e-6 kNmm`, `max_feas = 1.29e-10 <= 1e-7`, `mpc_err = 0.0 mm`), `100.0%` `LOP2_COMMIT` coverage (`4,812` nodes + `18,297` GPs per increment), zero healing (`adv_irrev_ok = True`), monotone GP history (`hist_monotonic_ok = True`), and **verified forward spatial crack-front propagation (`+0.9430 mm`: `12.3173 -> 13.2603 mm`, `55 -> 63` connected `d >= 0.5` elements)**.
   - **Honest Diagnostic Limitations Preserved:** (a) `Step-2-Advance` stopped cleanly at the deck's `INC=300` cap (`u2 = 0.060659 mm`, `+0.003124 mm` past Hold) before the `+0.01 mm` (`0.067535 mm`) horizon (`adv_endpoint_passed = False`; production RIKS Advance steps will use `INC=1200`); (b) 3 intermediate increments logged tiny `-1.70e-23` machine-roundoff undershoots on intact nodes (identical in nature to N1's `-1.42e-24` historical undershoot), whereas BOTH Hold `(1,1)` and Terminal `(2,300)` satisfied exact `[0.0, 1.0]`.
2. **Closed `REV312-R6-G02` & Hardened Suite:** Updated `scripts/validation/prepare_case3_r5_incr_u_candidates.py` (`U13` header check + duplicate `*NODE`/`*ELEMENT`/`*INITIAL CONDITIONS` ID rejection) with dedicated unit test `test_r6_g02_strict_validator_rejects_missing_u13_and_duplicate_ids` (`13/13` Package 312 pytest PASS, `49/49` + thesis PS1 bridge suites PASS).
3. **Offline Proactive Causal Resolved-Donor Proof (`-0.5076%` Coupled Hold Continuity!) & Ready Production Candidate `N0_RES`:**
   Constructed the purely geometric, isotropic notch-resolved virgin donor `PK_C3_N0_RES_DONOR.inp` (`R_notch = 3.0 mm` around known geometric notch `(10.0, 70.0) mm`, zero future crack-path corridor; `10,643` physical elements: `8,622` Q4 + `2,021` T3; `core_h_max = 0.1364 mm`, **`h/l0 = 0.4787 <= 0.5`**; frozen Package 304 UEL `DF936C9F...`). Offline coupled PDAS verification (`n0_res_r3p0_offline_hold_continuity_proof.json`) proved that triggering causal `F1852` remeshing while the active crack envelope remains inside the resolved zone (`N0_RES 10,643 elems -> N1_RES 11,403 elems`, `+760` elements, `100%` GP coverage, `0` fallbacks) achieves **`-0.5076%` coupled fixed-load Hold reaction-force continuity** (`3.922977 -> 3.903065 kN`, `6` iterations, `d_max = 0.6002 -> 0.6002`) — **24x smaller than the `-12.04%` coarse-donor jump** and **10x tighter than the unchanged `<= 5.0%` gate**. Live read-only `Invoke-Mode1Execution.ps1 -VerifyOnly` on `M1_MC_C3_N0_RES_AUTHORIZATION.json` (`4CE2ED12...`) returned **`TECHNICAL_PREFLIGHT_PASS`** (`0` PBS submissions consumed).
4. **Parallel Secondary Workstream (`SUPERVISOR_RELEASE_01..02` for Prof. Stephan Roth):** Completed inventory (`docs/validation/SUPERVISOR_RELEASE_01_INVENTORY.md`) and clean portable scaffold under `release/Adaptive_Remeshing_PFF/` (`README.md`, `requirements.txt`, `KNOWN_LIMITATIONS.md`, `CHANGELOG.md`, `config/{case1_mode1,case3_notch_holes}.json`, `run_benchmark.py` verified via `--check-env` and `--mode verify-offline`, `0` PBS submissions, no external sharing).

---

## 2. Live `1426917.mmaster02` Execution & Frozen 301-Increment Audit

### 2.1 Scheduler & Execution Metadata

| Field | Verified Value |
|---|---|
| PBS Job ID | `1426917.mmaster02` (`M1_MC_C3_CTRL_A_SOLVE`) |
| Reservation ID | `RES-M1C3-N2-95D0E4F374BE-M1_MC_C3_CTRL_A_SOLVE` |
| Manifest SHA-256 | `95D0E4F374BEB14282C9C641BC3D55C0A5AB689DD17A7AF98F6BAE9FEE158C69` (unchanged R6) |
| Input Deck SHA-256 | `7CBE8A3AD8C70E0EE4938CEEF1814F0CB92E01E6B3775A73007100B44E9F3C3E` |
| UEL Source SHA-256 | `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696` |
| Execution Node / Resources | `mnode098/0`, `1` CPU, `16 GB` requested (`2,704,204 KB` used), `2h` wall limit |
| Terminal State & Timing | `job_state = F`, **`Exit_status = 0`**, `cput = 00:06:33`, `walltime = 00:06:53` |
| Accepted Increments / Cutbacks | `301` (`Step-1 Inc 1` + `Step-2 Inc 1..300`), **`0` cutbacks**, `THE ANALYSIS HAS COMPLETED SUCCESSFULLY` |
| Audit Runtime (`mlogin01`, Python 3.11.7) | `84.4 s` across all `301` increments (`ctrl_a_1426917_scientific_audit.json` `EC10D511...`) |

### 2.2 Frozen Scientific Acceptance Gate Summary (301 Increments)

| Gate / Quantity | Frozen Threshold | `1426917` Step-1 Hold `(1,1)` | `1426917` Step-2 Worst-Case / Terminal `(2,300)` | Status |
|---|---|---|---|---|
| Hold Displacement `u2_rp` | `0.05753526875958086 +/- 1e-6 mm` | `0.05753526875958086 mm` (`err = 0.0`) | Terminal `u2 = 0.0606594769 mm` (`INC=300` cap) | Hold **PASS** / Adv Horizon **PARTIAL (`INC=300`)** |
| Hold Reaction Force `RF2` | `4.178104169212716 kN +/- 5.0%` | `4.17810416921272 kN` (**`+8.503e-14%`**) | Peak `4.257057 kN` (`Inc 151`); Term `4.239242 kN` | **PASS** (14-digit identity) |
| Free Mechanical Residual | `<= 1.0e-7 kN` | `1.2436e-14 kN` | Max `9.4610e-11 kN` (Term `1.1663e-13 kN`) | **PASS** (`1,057x` margin) |
| Dirichlet RF Residual | `<= 1.0e-7 kN` | `3.0254e-15 kN` | Max `4.2466e-15 kN` | **PASS** |
| RP Coupling Residual | `<= 1.0e-7 kN` | `4.4409e-15 kN` | Max `2.9310e-14 kN` | **PASS** |
| MPC Kinematic Error | `<= 1.0e-12 mm` | `0.0 mm` | Max `0.0 mm` | **PASS** |
| Phase Stationarity | `<= 1.0e-6 kNmm` | `3.1340e-17 kNmm` | Max `1.4712e-10 kNmm` | **PASS** (`6,797x` margin) |
| PDAS Projection `Phi` | `<= 1.0e-6 kNmm` | `4.4409e-15 kNmm` | Max `1.2893e-10 kNmm` | **PASS** (`7,756x` margin) |
| Damage Feasibility Viol. | `<= 1.0e-7` | `4.4409e-15` | Max `1.2893e-10` | **PASS** (`776x` margin) |
| Node / GP Commit Coverage | `100%` (`4,812` / `18,297`) | `100.0%` / `100.0%` | `100.0%` / `100.0%` across all `301` incs | **PASS** |
| Irreversibility & Monotone `H` | Healing `<= 1e-7`, `dH >= -1e-12` | `0` violations | `0` violations (`Min dd = -1.73e-17`) | **PASS** |
| Raw Damage Bounds `[0, 1]` | Exact `[0, 1]` at Hold & Terminal | `[2.3886e-26, 1.0]` (**PASS**) | Term `[3.2194e-26, 1.0]` (**PASS**); 3 intermed. incs `-2.0e-25` to `-1.7e-23` | Hold & Term **PASS**; 3 intermed. roundoff reported |
| Connected Spatial Crack Growth | `new_elems > 0` & `dtip_x > 1e-4` | `tip_x = 12.3172703 mm` (`55` elems) | `tip_x = 13.2602949 mm` (**`+0.9430 mm`**, `63` elems, **`+8` broken**) | **PASS** |

### 2.3 `CASE3-ENERGY-01` (Status: **OPEN**) Chronological Budget for `1426917.mmaster02`

| Phase | Signed `W_ext` (kNmm) | Abs `W_ext` (kNmm) | `dE_elas` (kNmm) | `dE_frac` (kNmm) | `dE_total` (kNmm) | Signed Gap `W - dE` (kNmm) |
|---|---:|---:|---:|---:|---:|---:|
| Mapping (Same-Mesh Control A) | `0.0` | `0.0` | `0.0` | `0.0` | `0.0` | `0.0` |
| Mech. Reinit (`INCR_U_MODE`) | `0.0` | `0.0` | `0.0` | `0.0` | `0.0` | `0.0` |
| Step-1 Hold (`Inc 1`) | `0.0` | `0.0` | `-3.141e-9` | `+4.809e-11` | `-3.092e-9` | `+3.092e-9` (CSV 8-sig-fig format) |
| Step-2 RIKS Advance (`Inc 1..300`) | `+0.013196928` | `+0.013352230` | `+0.008380920` | `+0.004562296` | `+0.012943216` | `+0.000253712` (`1.900%` of `Abs W_ext`; `0.177%` of `E_term`) |
| **Continuous Chain Closure** | Donor `E_tot = 0.130181296` | Term `E_tot = 0.143124509` | Reconstructed `0.143124509` | — | — | **`chain_closure_error = 0.0 kNmm`** |

*Diagnostic observation for `CASE3-ENERGY-01`:* Notice `advance_signed_gap (+0.000253712 kNmm) == advance_sum_abs_inc_gaps (+0.000253712 kNmm)`, meaning every single RIKS increment exhibits a small positive `dW_ext - dE_tot > 0` (`max = 2.223e-6 kNmm/inc`) during active crack dissipation, while `advance_abs_w_ext - advance_signed_w_ext = 0.0001553 kNmm` explicitly accounts for the legitimate RIKS snap-back reversal (`Inc 204-215`). `CASE3-ENERGY-01` remains **OPEN** for multi-cycle assessment across non-matching adaptive transitions.

---

## 3. Offline Proof of Proactive Causal Resolved-Donor Continuity & Ready `N0_RES` Production Candidate

Live `1426917.mmaster02` confirms the `INCR_U` restart mechanics (`+8.50e-14%` Hold identity, `0`-cutback RIKS continuation). As established in R5 (`C3-CONTROL-C` / `C3-CONTROL-D`), refining the under-resolved 4,671-element N1 donor retroactively (`h/l0 ~ 2.3-3.5` at tip `x = 12.32 mm`) lowers Bourdin numerical toughness `1 + h/(2 l0)` by `-34%`, producing an intrinsic `-12.04%` coupled Hold force drop.

To eliminate this coarse-donor artifact **strictly causally (zero future crack corridor, zero parameter changes)**, we constructed `PK_C3_N0_RES_DONOR.inp` (`models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n0_resolved_donor/`) by applying purely geometric isotropic refinement (`R_notch = 3.0 mm`) around the known geometric notch tip `(10.0, 70.0) mm`:

| Metric | Original Coarse N1 Donor | Proposed `N0_RES` Virgin Donor (`R_notch = 3.0 mm`) | Causal Offline `N0_RES -> N1_RES` Transition |
|---|---|---|---|
| Physical Elements | `4,671` (`4,671` Q4) | **`10,643`** (`8,622` Q4 + `2,021` T3) | **`11,403`** (`+760` elements; changed mesh) |
| Phase Nodes | `4,812` | `9,842` | `10,491` |
| Core `h_max` / `l0` | `~2.3 - 3.5` (under-resolved) | **`0.4787 <= 0.5`** (`0.1364 mm`) | **`0.2456 <= 0.5`** (`0.0700 mm`) |
| `min_gp_detj` | `0.000447` | `0.000447` (unchanged floor) | Positive, zero inversions |
| GP History Transfer | — | Virgin `(u=0, d=0, H=0)` | `100.0%` coverage, **`0` fallbacks** |
| Coupled Hold `RF2` Diff | `-12.04%` (retroactive N1->N2) | — | **`-0.5076%`** (`3.922977 -> 3.903065 kN`, `6` iters, `d_max = 0.6002 -> 0.6002`) |
| UEL Source | Frozen Pkg 304 `DF936C9F...` | Frozen Pkg 304 `DF936C9F...` | Isolated `INCR_U` `244B5A2C...` (for live N1_RES+) |

### Proposed Bounded `N0_RES` HPC Execution Request (`120 -> 122`, `max_submissions = 2`)

- **Manifest:** `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n0_resolved_donor/M1_MC_C3_N0_RES_AUTHORIZATION.json` (`4CE2ED129F9A36D747687D5F924D8929607E6DC281070D8048B76C045229B66F`)
- **Input Deck:** `PK_C3_N0_RES_DONOR.inp` (`A3C1D8E3D9C82D42EEF9B6AA1EBAC929FC01093EEF0ABF375432342A500C53C7`)
- **Adapter / Entrypoint:** `mode1-case3-methodc-v1` exclusively via `scripts/hpc/Invoke-Mode1Execution.ps1` (`automatic_retry = false`, `/scratchtemp/pr21vyci/runs/mode1_312_case3_n0_resolved_donor`)
- **Live Read-Only Preflight:** `Invoke-Mode1Execution.ps1 -DryRun` (`Exit 0`) and `-VerifyOnly` on `mlogin01` (**`TECHNICAL_PREFLIGHT_PASS`**, `active jobs = 0`, `0` PBS submissions consumed)
- **Named Jobs:**
  1. `M1_MC_C3_N0_RES_DC` (`1` CPU, `16 GB`, `1 h`, `entry_imfdfkmq`, `120 -> 121`): Datacheck bootstrap verifying `0` errors, `ifort`, `license4`, and `N2_DATACHECK_RECEIPT.json`.
  2. `M1_MC_C3_N0_RES_SOLVE` (`1` CPU, `16 GB`, `4 h`, `entry_imfdfkmq`, `121 -> 122`, gated on fresh `M1_MC_C3_N0_RES_DC` PASS): Virgin `Step-1 *STATIC` (`0 -> 0.0480 mm`) + `Step-2 *STATIC, RIKS` (`INC=400`, stop at `0.0535 mm`) using frozen Package 304 UEL `DF936C9F...`, providing the authentic resolved donor snapshot for the genuine multi-cycle `N0_RES -> N1_RES -> N2_RES` adaptive remeshing campaign using validated `INCR_U` (`244B5A2C...`).

---

## 4. Verification & Artifact Hash Manifest

### 4.1 Automated Verification Executed

- `pytest -q tests/unit/test_case3_package312_n2_n3_hpc.py`: **`13/13` PASSED** (including new `test_r6_g02_strict_validator_rejects_missing_u13_and_duplicate_ids`).
- `tests/unit/test_bridge_research_contract.ps1`: **`49/49` PASSED** (`Exit 0`).
- `tests/unit/test_bridge_thesis_review.ps1`: **ALL THESIS BRIDGE TESTS PASS** (`Exit 0`).
- `Invoke-Mode1Execution.ps1 -DryRun` & `-VerifyOnly` on `M1_MC_C3_N0_RES_AUTHORIZATION.json`: **`TECHNICAL_PREFLIGHT_PASS`** (`Exit 0`, `0` submissions).
- `release/Adaptive_Remeshing_PFF/run_benchmark.py --check-env` & `--mode verify-offline`: **PASS** (`Exit 0`).

### 4.2 Artifact & Figure Manifest

| Artifact (Repository-Relative Path) | SHA-256 |
|---|---|
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_scientific_audit.json` | `EC10D511BDD8E0608FD3B29C8AB85F4F7CDE3DD983235C64A4C07C953C61F2D5` |
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_chronological_curve.csv` | `5AA83789023B0A73F1DEE789D81D378DDB18C14E6C278AC8C0F356130D6E18FA` |
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/ctrl_a_1426917_hold_and_terminal_fields.npz` | `3AA76B2C7657069A399CD54B99142B992A37DB5C73BB6655746BD8DECB73B504` |
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/qstat_xf_1426917.txt` | `8A58FA0EBDDC34DEC4D9B7572A21A8194F673C2C6703742EBE1B4DF9D2589316` |
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/PK_C3_CTRL_A_SAME_MESH_INCR_U_sta.txt` | `6EF36577B210EBB6B3384EB9325E1ECEE350753D0A5F6D1DDDC5EC83812B166B` |
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/uel_energy_balance.csv` | `1875EBEFC147091104018F629BE6BF8445C51464E55DB30FAD70D26C11F863C3` |
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/uel_commit_rollback_audit.csv` | `B66F773AA506E9C4A1D677FFB350863934DE980021F324FAE5CE6463A898B1E5` |
| `results/validation/evidence_stage_n2_1426917_ctrl_a_solve/n0_res_r3p0_offline_hold_continuity_proof.json` | `6FEA227292F4F77B0E2F77E2A5395FF852DA92FB5246AF2A5AC3DDCFAB8B48D9` |
| `results/figures/method_c_case3_ctrl_a/fig_ctrl_a_1426917_hold_identity_and_riks_advance.png` | `2615EF3B550DD2E736DFB91892B4BE58C0D3696E6944426A0F2E698531B6259E` |
| `results/figures/method_c_case3_ctrl_a/fig_ctrl_a_1426917_damage_propagation.png` | `A1B4516185802533EF4FC5AF883C9A8587ADFE94FA1BB9D98A9DCCCB87898CED` |
| `results/figures/method_c_case3_ctrl_a/fig_n0_res_geometric_notch_donor_mesh.png` | `F06EBFE3050C88C017CD1354C87379EEC57019C9E0638A629A370368D8EBBF0E` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n0_resolved_donor/PK_C3_N0_RES_DONOR.inp` | `A3C1D8E3D9C82D42EEF9B6AA1EBAC929FC01093EEF0ABF375432342A500C53C7` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n0_resolved_donor/M1_MC_C3_N0_RES_AUTHORIZATION.json` | `4CE2ED129F9A36D747687D5F924D8929607E6DC281070D8048B76C045229B66F` |
