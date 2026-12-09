# Method C Case 3 Live N0_RES Donor (`1426939.mmaster02`), Causal Non-Matching `N0_RES -> N1_RES` Adaptive Package, and Hardened 4-Benchmark Supervisor Release (v3)

- **Date:** 2026-12-09
- **Master Research Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN**)
- **Active Cluster:** Compute Cluster 2019 (`mlogin01.cluster`, queue `entry_imfdfkmq`, storage `/scratchtemp/pr21vyci/runs/`)
- **Cumulative PBS Submissions:** `122` (`1426939.mmaster02` completed `F / Exit_status = 0`; `0` active jobs; `0` new submissions during `N1_RES` preparation and Workstream B hardening)
- **Frozen Assets Preserved Unchanged:**
  - Package 304 virgin coupled UEL `f42_mixed_uel_v3_r2.for`: `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`
  - Verified Package 312 R6 `INCR_U` restart UEL `f42_mixed_uel_v3_r2_incr_u.for`: `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`
  - Shared isoparametric GP transfer engine `scripts/state_transfer/isoparametric_gp_transfer.py`: `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`
  - Case 3 material parameters unchanged: `E = 210 kN/mm^2`, `nu = 0.30`, `Gc = 0.00228 kN/mm`, `l0 = 0.285 mm`, `k_res = 1e-7`, thickness `1 mm`, plane strain.

---

## Workstream A (Priority 1 — Numerical Research): Live `N0_RES` Solve (`1426939.mmaster02`) & Causal Non-Matching `N0_RES -> N1_RES` Adaptive Package

### A.1 Live Execution & 420-Increment Chronological Audit of `M1_MC_C3_N0_RES_SOLVE` (`1426939.mmaster02`)

Executed via `scripts/hpc/Invoke-Mode1Execution.ps1` after Muse approval (`HND-METHODC-CASE3-PKG312-DC1426933-REVIEW-20261209-001`, `6EDDEB35...`) of datacheck `1426933.mmaster02`:

| Metric | Verified Result (`1426939.mmaster02`) | Gate / Requirement |
|---|---|---|
| PBS state / exit status | `job_state = F`, `Exit_status = 0`, `mnode098/0` | Clean solver exit |
| Compute cost (1 CPU, 16 GB) | `cput = 00:22:23`, `walltime = 00:23:09`, `mem = 7,057,548 KB` | Within `4 h` / `16 GB` |
| Accepted increments / cutbacks | `420` (`20` STATIC + `400` RIKS), `0` cutbacks | `THE ANALYSIS HAS COMPLETED SUCCESSFULLY` |
| Exact `LOP2_COMMIT` coverage | `420 / 420` keys, `0` duplicates, `9,842` nodes & `36,509` GPs/inc | `100%` coverage |
| Worst free mechanical residual (all 420 incs) | `5.806e-11 kN` (terminal `1.423e-14 kN`) | `<= 1e-7 kN` |
| Worst Dirichlet / RP / MPC residuals | `3.206e-15 kN` / `3.020e-14 kN` / `0.0 mm` | `<= 1e-7 kN`, `<= 1e-12 mm` |
| Worst stationarity / PDAS projection / feasibility | `7.607e-11 kNmm` / `8.473e-11 kNmm` / `3.839e-11` | `<= 1e-6 kNmm`, `<= 1e-7` |
| FIL vs `LOP2_COMMIT` parity | `max |d diff| = 5.55e-17`, `max |lam diff| = 4.24e-22`, `max |lb rec| = 5.55e-17` | Machine precision |
| History monotonicity (`min Delta H`) | `0.0` across all `420` increments | `>= -1e-12` |
| Peak response (`Step 2, Inc 52`) | `u2 = 0.05016889 mm`, `RF2 = 3.93240563 kN`, `d_max = 0.6519`, `tip_x = 10.178 mm` | Authentic RIKS snap-back |
| Terminal causal donor (`Step 2, Inc 400`) | `u2 = 0.04573106 mm`, `RF2 = 3.47805098 kN`, `d_max = 1.0000` | Exact raw `[0, 1]` (`min_d = +1.38e-24`) |
| Spatial crack propagation & buffer | `tip = (11.1679, 69.9889) mm` (`+1.168 mm`), `131` nodes `d >= 0.5`, `169` elems, `buffer = 1.9184 mm` | Strictly inside `R_notch = 3.0 mm` (`>= 1.0 mm` buffer) |

- **Honest Roundoff Reporting:** Across all 420 increments, `24` intermediate increments exhibited tiny floating-point negative undershoots down to `-1.7257e-23` (`0` overshoots). Both peak (`+1.24e-24`) and the selected terminal donor checkpoint `(2, 400)` (`+1.3813e-24` to `1.000000000`) satisfy exact raw `[0.0, 1.0]` admissibility.
- **`REV312-N0-DC-G01` Distorted Overlay Elements (Closed):** Confirmed from `1426933` `.dat` that the 2 distorted `CPE4` overlay warnings belong to far-left donor-inherited boundary elements `phys=1848` (`overlay=23134`, centroid `(0.706, 69.448)`, `9.31 mm` behind notch) and `phys=1391` (`overlay=22677`, centroid `(0.156, 69.029)`, `9.89 mm` behind notch) — far outside the crack zone and with zero effect on residuals (`1.42e-14 kN`).
- **`CASE3-ENERGY-01` Status (Retained `OPEN`):**
  - `cum_signed_w_ext = 0.08398737 kNmm`, `cum_abs_w_ext = 0.12091922 kNmm`
  - `terminal_e_elas = 0.07952747 kNmm`, `terminal_e_frac = 0.00455994 kNmm`, `terminal_e_total = 0.08408741 kNmm`
  - `terminal_signed_gap = -1.0004e-4 kNmm` (`sum_abs_inc_gaps / cum_abs_w_ext = 0.0827%`, `max_abs_inc_gap = 2.6716e-6 kNmm`).

#### Authentic `1426939.mmaster02` Evidence Hashes (Remote vs Local Byte-Exact Match)
- `results/validation/evidence_stage_n2_1426939_n0_res_solve/n0_res_1426939_scientific_audit.json`: `402620CC8C72C01270C8389F9DDFE6ACAB454295D98CD5BE842817B0FB026C0E`
- `results/validation/evidence_stage_n2_1426939_n0_res_solve/n0_res_1426939_chronological_audit.csv`: `8D9405266751737358126596D11CBF3EB5CFA0ABDA6735CFDBC50112871DBECD`
- `results/validation/evidence_stage_n2_1426939_n0_res_solve/PK_C3_N0_RES_DONOR_causal_checkpoint_state.npz`: `137854526C5F06AC115720FD9574DF33B16F85AE42C3D3ABC6CF4E2C0A6A7B1E`
- `results/validation/evidence_stage_n2_1426939_n0_res_solve/audit_1426939_log.txt`: `3062EFA15D8EC931804B0FE1AB43DEE323999EBDC5005D9DBF8DEAA11D3ADC4F`

---

### A.2 Live Non-Matching Causal Adaptive Cycle 1 Package: `N0_RES -> N1_RES` (`INCR_U`)

Built from the authentic live `1426939.mmaster02` donor checkpoint `(2, 400)` (`13785452...`) using `scripts/validation/prepare_case3_n1_res_adaptive.py`:

- **Strictly Causal Isotropic Front-Tracking Refinement (`conformal_f1852_remesher.py`):**
  - Default `causal_halo_radius_mm = 0.0` preserved for full backwards compatibility (`13/13` Package 312 unit tests pass unchanged).
  - For proactive Method C front tracking on `N0_RES`, enabled isotropic `causal_halo_radius_mm = 3.0 mm` (`~10.5 * l0`) centered strictly on the measured `d >= 0.5` nodes (`131` nodes, `tip = (11.168, 69.989) mm`) with target `h <= l0 / 2 = 0.1425 mm` — zero future crack-corridor assumption.
  - Visual inspection caught that point-local `d >= 0.01` alone refined only `119` far-field pin-hole elements while leaving the advancing front unrefined; enabling the isotropic `R = 3.0 mm` causal halo cleanly refined `77` Pass-1 + `67` Pass-2 front-crescent elements ahead of the crack tip (`x = 11.2 -> 14.2 mm`) down to `h <= l0 / 2`.
- **Receiver Mesh & State-Transfer Verification (`n1_res_preparation_audit.json`):**
  - Physical mesh: `10,643 -> 12,208` elements (`+1,565`, `+14.70%`; `9,261` Q4 + `2,947` T3, `10,958` phase nodes), `core_h_max = 0.1027 mm` (`h/l0 = 0.3603 <= 0.5`), `min_gp_detj = 4.47e-4 > 0`, `150` analytical transition-centroid irreversibility guards, canonical mesh hash `2C4A8E21726E2AC3C2A4EBC3F87DEE04A3844C08A93324E087A3C7F7329EA65F` (`!=` donor).
  - GP history transfer (`6B421EB1...`): **`39,991` receiver GPs, `100.0%` coverage, `0` fallbacks**.
  - Common-point irreversibility (`33,008` samples, `100.0%` coverage): `min(lb_recv - lb_donor) = -6.953e-14` (`1.4e6x` smaller than `1e-7` gate), `max |u1 diff| = 1.548e-5 mm`, `max |u2 diff| = 1.731e-5 mm`.
  - Mapping energy (`CASE3-ENERGY-01 OPEN`): donor `0.08408741 kNmm` -> mapped `0.08410627 kNmm` (`+1.886e-5 kNmm`, **`+0.0224%`**).
  - **Offline Sparse Coupled PDAS Fixed-Load Hold Proof (exact UEL physics):**
    - Donor `RF2 = 3.478051 kN` -> Receiver Hold `RF2 = 3.461516 kN` (**`-0.016535 kN` = `-0.4754%`**, strictly inside the frozen `+/- 5.0%` band `[3.304148, 3.651954] kN` — **10.5x better than the 5.0% gate**!).
    - Converged in **`7` iterations** with `ru_free = 3.33e-14 kN`, `stat = 1.39e-17 kNmm`, `phi = 1.45e-17 kNmm`, exact physical bounds `[1.38e-24, 1.0]`.
  - **2-Step `INCR_U` Deck (`PK_C3_N1_RES_INCR_U.inp`, SHA-256 `6E241C5D7BFD7DDC265FBFB63DE752C43F21381B273EAC2B822D4787AE05F74C`):**
    - Uses verified `f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C...`), uniform `VARIABLES=34`, `u5_coord_check = 0.0 mm`, `g02_elem_vs_u5_dbase_max_diff = 0.0`, `Step-1-Hold *STATIC (du2=0.0)` + `Step-2-Advance *STATIC, RIKS (du2=+0.01 mm, INC=800)` (eliminating Control A's `INC=300` cap, `REV312-CTRL-A-G01`).
  - **Qualified HPC Staging & Read-Only Preflight:**
    - Manifest `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n1_res_adaptive/M1_MC_C3_N1_RES_AUTHORIZATION.json` (`580C9803612978C754F495B993E1A6ED19F5958C915C7E6A796CEC503A161371`), adapter `mode1-case3-methodc-incr-u-v1`, `1` CPU, `16 GB`, `1 h` DC + `4 h` SOLVE, `automatic_retry = false`, `historical_cumulative_pbs_submissions = 122`.
    - Staged on `/scratchtemp/pr21vyci/runs/mode1_312_case3_n1_res_adaptive/` and verified via read-only `Invoke-Mode1Execution.ps1 -VerifyOnly`: **`TECHNICAL_PREFLIGHT_PASS: datachecks=BOOTSTRAP_DC_READY__SOLVE_PENDING; active jobs=0; login notifications verified; compute delivery=UNRESOLVED`** (`0` new submissions).

### A.3 Visually Inspected Commit-Pinned Figures
1. `results/figures/method_c_case3_n0_res/fig_n0_res_1426939_curve_energy_residuals.png` (`C1F96335F6EEC1F65756B778537954F5C113724AAC101B919EFE2EA836289600`): 420-increment `RF2-u2` snap-back loop + `N1_RES` Hold continuity point, `+1.168 mm` crack growth & `1.918 mm` buffer, `CASE3-ENERGY-01 (OPEN)` curves, and all 7 frozen residual gates.
2. `results/figures/method_c_case3_n0_res/fig_n0_res_to_n1_res_mesh_and_damage.png` (`74606017D5CD409A7E197E5F6AAA92485C48917BA2ECA9412DA6746B0BC17B18`): Live `N0_RES` donor raw `d`, discrete causal marking membership (`77` `R=3 mm` front-halo + `169` resolved core seeds + `119` far-field F1852 envelope), and conformal `N1_RES` receiver (`12,208` elems) with extended `h <= l0/2` zone ahead of the tip.

---

## Workstream B (Priority 2 — Supervisor Software Release for Prof. Stephan Roth): `RELEASE-G01` through `RELEASE-G13` Closure & Compiled PDF Manuals

All 13 audit gaps (`RELEASE-G01..G13`) identified on commit `0cc442a00` were resolved in `scripts/validation/build_supervisor_release_4cases.py` and `scripts/validation/build_supervisor_manuals_pdf.py` (`0` PBS submissions; **NOT** emailed or shared externally):

- **`RELEASE-G01 / G02` (Exact Executed Geometry & Material Parity):** Corrected `Case_2` hole to `(0.65, 0.65), r = 0.10 mm`, `Case_3` central hole to `(36.5, 51.0), r = 10.0 mm` (documenting `1425066` `l0=0.15, Gc=0.0027` vs adaptive/improved `l0=0.285, Gc=0.00228`), and `Case_4_Seven_Holes` (mapped to internal repository ID `Case_5`) to all 7 exact individual holes (`3 x r = 0.10 mm` + `4 x r = 0.05 mm`) and executed `l0 = 0.0080 mm`.
- **`RELEASE-G03 / G04 / G05 / G06` (Standalone Portability & Fail-Closed CLI):** Added standalone `src/portable_state_transfer.py` (zero repo-parent imports), bundled `PK_METHOD_C_CASE3_COARSE_JOB1.inp` + physical decks + `benchmarks/conventional_generator/generate_normal_decks.py`, and enforced explicit `--cpus`, `--uel`, `--abaqus-cmd` propagation with non-zero fail-closed exits (`--abaqus-cmd nonexistent` -> `Exit 3`).
- **`RELEASE-G07..G13` (Complete Cycle History, Energy Accounting, Automated MP4 Pipeline, Honest Status):** Bundled all 22 extracted adaptive cycle JSONs (`case1_cycle0..5`, `case2_cycle0..4`, `case5_cycle0..10`), historical Case 3 Cycle 1/2 energy CSVs, chronological `frame_manifest.json` per case, and verified **outside the repository** in `%TEMP%\clean_pff_release_test`:
  - `--check-env`: `standalone_core: OK`
  - `--benchmark all --mode verify-offline`: generated **59 PNGs + 8 playable FFmpeg H.264 MP4s**, returning honest `PARTIAL_REFERENCE_AVAILABILITY`
  - `--strict-complete`: returned fail-closed `Exit 10`
- **4 Compiled University-Quality LaTeX PDF Manuals (bundled in `release/Adaptive_Remeshing_PFF/manuals/`):**
  - `Installation_Manual.pdf`: `9DFD1B6D68DD1A879C8161943B1DB8D01F6B64EA719B8516471CD1669C0814CD` (`146,579` bytes)
  - `User_Manual.pdf`: `144F1DDA58D0F82F02411DA9D65EC88F51159C7043F6E91BA29837DF0CDA6CF7` (`153,226` bytes)
  - `Technical_Manual.pdf`: `F7604FF68DB702BA0684FB54C1D06BE0937A6081760B40F63D57EE0AC6B00E1A` (`202,648` bytes)
  - `Benchmark_Manual.pdf`: `3B1122870EB41D55C8A55B897DD86F6D967E6ABC8EA6BF4AFC177B3709B5BC04` (`211,103` bytes)
- **Release Manifest:** `release/Adaptive_Remeshing_PFF/RELEASE_MANIFEST.json` (`103` hashed artifacts, SHA-256 `7F0230B5E4A1923D7A96CC5B61F5C30BB95CE926AEDBF6DF9F279B0B4FB592A8`).

---

## Bounded Next HPC Execution Request (Pending Muse Approval)

Request bounded authorization for **2 sequential PBS submissions (`122 -> 124`, `maximum_simultaneous_jobs = 1`, `automatic_retry = false`)** on Compute Cluster 2019 (`entry_imfdfkmq`, `1 CPU`, `16 GB` each) via `scripts/hpc/Invoke-Mode1Execution.ps1`:
1. **`M1_MC_C3_N1_RES_DC`** (`1 h`, `PK_C3_N1_RES_INCR_U.inp` `6E241C5D...`, `f42_mixed_uel_v3_r2_incr_u.for` `244B5A2C...`) — must pass with `0` errors, `license4` attribution, and hashed `N2_DATACHECK_RECEIPT.json`.
2. **`M1_MC_C3_N1_RES_SOLVE`** (`4 h`, strictly dependent on `M1_MC_C3_N1_RES_DC` PASS) — execute the first live non-matching causal adaptive cycle (`N0_RES -> N1_RES`) through `Step-1-Hold` (target `RF2 in [3.304, 3.652] kN`, offline prediction `-0.4754%`) and `Step-2-Advance` RIKS (`du2 = +0.01 mm`, `INC = 800`), followed by full frozen chronological audit to qualify `N1_RES` as donor for Cycle 2 (`N1_RES -> N2_RES`).
