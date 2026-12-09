# Method C Case 3 Package 312: N1 Recovery, Compute Cluster 2019 Readiness, and N2/N3 Execution Proposal

- **Date**: 2026-12-09
- **Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)
- **Package**: `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc` (`PACKAGE_MANIFEST.json` SHA-256 `B82DE3EB67431FFFE811328EF9FE9DEBB35F984287F7857BEAF2EE66568832C5`)
- **Cumulative Historical PBS Submissions**: `113` preserved (`0` new submissions executed in this session; live N2 execution requires independent review/authorization)
- **Reference Frozen UEL**: `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for` (SHA-256 `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`)
- **Shared GP Transfer Engine**: `scripts/state_transfer/isoparametric_gp_transfer.py` (SHA-256 `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`)

---

## 1. Recovered N1 Donor Provenance and Honest Audit Limitations

Recovered from Google Drive (`L:\My Drive\Master_thesis\Method_C_Case3\`) into `results/validation/evidence_stage_n1_imfd026_r1/` and registered in `results/validation/case3_stage_n1_c0_constr_imfd026_r1.json`:

- **Experiment / Reservation**: `N1_C0_CONSTR_ROTATION_CONTROL_R1` / `RES-IMFD026-N1-SOLVE-20261208-003` (`imfd026`, Package `311_r1`)
- **Classifications**: Automated `PASS_N2_ELIGIBLE`; Independent `PASS_INDEPENDENT_N1_EVIDENCE_CHECKS_N2_PREPARATION_ONLY` (`independent_n2_execution_authorized = false`)
- **Verified SHA-256 Digests**:
  - Terminal Donor NPZ (`PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz`): `0994689F1FB181345BBB12B29E642E42F67EADB56CA1FB15BB47DE949ED2483A`
  - Input Deck (`PK_C3_STAGE_N1_C0_CONSTR.inp`): `1401D3587ABFE3E7C139CEC2E0768CABF1A846E1B17BB3C052972F872A87CBA2`
  - Scientific Audit (`PK_C3_STAGE_N1_C0_CONSTR_scientific_audit.json`): `025B66006F808CFAE3C9EE698E45262A9008B3178763A30969C24648505F6F93`
  - Chronological CSV (`PK_C3_STAGE_N1_C0_CONSTR_chronological_audit.csv`): `B40E021BED9F040F00AAB2C74553D142F44C9B27EDBC569AD6E0C7F00C20C6FE`
  - Independent Review (`independent_review.json`): `4204E680363C85F12FA8E02894C168FB7D47D259933D3BAD4E1EAAFCC4A1E1DB`
  - Seed Elements (`damage_seed_elements.json`): `325E7874ECA31765C40D6335673142553CE5D668DAD34EFACF8EE83235B6D63E`
- **Verified N1 Metrics & Terminal State**:
  - Mesh / Increments: `4,671` physical elements, `4,812` phase nodes, `18,297` Gauss points; `20` STATIC + `214` RIKS = `234` accepted increments, `950` equilibrium iterations, `0` rejected STA attempts, `19,233` equations, `407.0 s` CPU, `425.14 s` walltime.
  - Terminal Equilibrium: `u2 = 0.05753526875958086 mm`, `RF2 = 4.178104169212716 kN` (peak `4.188984026173773 kN`), tip `(12.3172703, 69.7478256) mm`, `40` nodes with `d >= 0.5`, `55` diagnostic seed elements (`max_v d >= 0.5`).
  - Terminal Residuals: free mech `1.581e-14 kN`, Dirichlet `3.553e-15 kN`, RP coupling `1.421e-14 kN`, MPC kinematic `0.0 mm`, phase stationarity `3.928e-17 kNmm`, projection `6.072e-18 kNmm`, raw damage `[2.389e-26, 1.0]` (`0` below 0, `0` above 1).
  - Energy (`CASE3-ENERGY-01` OPEN): `W_ext = 0.13017138501316197 kNmm`, `E_elas = 0.12019417314058958 kNmm`, `E_frac = 0.009987123251905951 kNmm`, `E_total = 0.13018129639249554 kNmm`, signed terminal discrepancy `-9.911379e-6 kNmm` (`-0.007614%`), sum of absolute incremental discrepancies `0.00024229 kNmm` (`0.16075%` of `0.150726 kNmm` abs-work denominator).
- **Honest Limitations Preserved**:
  1. Independent verification reused the frozen FIL parser and residual calculations and did not reconstruct constitutive `H` independently at every increment.
  2. ODB extraction summary in the automated audit was `null`.
  3. Tiny historical negative numerical roundoff occurred prior to terminal (`max_raw_damage_below_zero = 1.421594500311971e-24`, `min_d_minus_running_lower_bound = -1.2372861329240648e-10`), while exact terminal raw bounds `[0, 1]` passed.
  4. Independent review explicitly did **not** authorize N2 solver execution.

---

## 2. Read-Only Compute Cluster 2019 Readiness (`mlogin01.cluster`)

- **Scheduler & Queues**: `mlogin01.cluster` reachable via `Invoke-GuardedSsh.ps1`; `0` active PBS jobs for `pr21vyci`; `entry_imfdfkmq` routing enabled & started to `normal_imfdfkmq` (`13` Run, `5` Que) / `short_imfdfkmq`; free CPUs verified across compute nodes (`mnode098`/`mnode100` 8/16 free; `mnode013..096` free capacity).
- **Software Toolchain**: `module load gcc/11.4.0 intel/2024.2.0 python/gcc/11.4.0/3.11.7 abaqus/2023` verified: Python `3.11.7`, NumPy `2.4.4`, SciPy `1.17.1`, `ifort`/`ifx` `2024.2`, Abaqus `2023` (Site ID `200000000053187`, `300` `abaqus`/`standard` tokens expiring `30-nov-2027`), `/usr/sbin/sendmail`, `~/.config/adaptive-remeshing/notifications.env` (mode `600`).
- **Storage & Execution-Adapter Finding (Critical)**:
  - `/scratch9` and `/scratch` are unmounted empty `40`-byte directories on `mlogin01`.
  - `/scratchtemp/pr21vyci` is mounted (`8.7T` free on `mnfs:/scratchtemp`).
  - Therefore Package 312 targets `/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc`.
  - Shared execution wrapper scripts (`scripts/hpc/Submit-Mode1Batch.ps1`, `mode1_execution_gate.py`, `preflight_package49_authorization.py`, `Invoke-Mode1Execution.ps1`) currently validate `/scratch9/pr21vyci/runs/mode1_...` and will require an explicit, bounded `/scratchtemp/pr21vyci` path update when N2 execution is authorized.

---

## 3. Stage N2 Causal `F1852` Conformal Remeshing, State Transfer, and Strict Deck Validation

Implemented in isolated Package 312 (`src/conformal_f1852_remesher.py`, `src/state_transfer_and_deck.py`, `src/hpc_controller.py`) and generated via `scripts/validation/run_case3_stage_n2_n3_pkg312.py --prepare-n2`:

### N2.1 Causal `F1852_MEASURED_DRIVER` Mesh (`M3-MESH-02`)
- **Indicator & Seeds**: `indicator_type = F1852_MEASURED_DRIVER`, `indicator_role = METHOD_C_DRIVER`, `selected_driver = CONSTRUCTED_DAMAGE_ENVELOPE` (`max(d) = 1.0 >= 0.5`). Exact `55/55` match verified between recomputed N1 elements with `max_v d >= 0.5` and `damage_seed_elements.json`.
- **Two-Pass Conformal Subdivision**: Pass 1 marked `261` elements (`646` split edges -> `6,060` elements); Pass 2 marked `58` elements (`134` split edges -> `6,360` physical elements).
- **Physical Change**: Donor `4,671` phys (`4,542` Q4 / `129` T3, `4,812` phase nodes) -> Receiver `6,360` phys (`5,344` Q4 / `1,016` T3, `6,076` phase nodes). Canonical mesh SHA-256 changed from `406050405F35FC2154BE6B0FC389C349ECB5168FF54C6D0AFB34600BB3366BC9` to `C4DA2F2E46EE62EFF6DA1EA78BDDD4661D10794385C28DD2CD27FD3AA76D9D53`.
- **Mesh Quality & Core Resolution**: `362` receiver elements in `d >= 0.5` core; `core_h_max = 0.112379 mm < l0/2 = 0.1425 mm`; `core_h_median = 0.076610 mm`; `min_gp_detj = 0.00075472 > 0`; `median_aspect_ratio = 1.298`, `max_aspect_ratio = 3.928`; `100%` notch, slit-flank, hole geometry, NSETs, and MPC equations preserved.

### N2.2 Authentic State Transfer & `L0-COMMONPOINT-01..03`
- **GP History `H` (`297 R2` / `6B421EB1...`)**: `22,392` receiver GPs (`21,376` Q4 + `1,016` T3), `0` fallbacks, `100.0%` coverage, `min H = 9.715e-12`, `max H = 6.5659`.
- **Nodal `d` / `lb` and `lam`**: Transferred authentically without clipping (`[0, 1]`), with analytical transition-centroid non-affine lower-bound guard (`163` transition guards, `max |g_cross| = 0.018039`). Signed multiplier `lam` explicitly initialized to `0.0` as an algorithmic PDAS variable recomputed in Step-1-Hold.
- **Sampled Common-Point Audit (`L0-COMMONPOINT-01..03`, `59,914` points total)**:
  - Donor nodes (`4,812`), Receiver nodes (`6,076`), Receiver GPs (`22,392`), Wake interior (`8,337`), Donor GPs (`18,297`): `0` out-of-domain points, `0` healing violations below `-1e-7`, `overall_min_diff_all_sets = -2.109335e-11 >= -1e-7`.
- **Displacement Continuity & Mapping Energy Audit**:
  - `max_common_point_u1_err = 1.875e-13 mm`, `max_common_point_u2_err = 2.086e-12 mm`.
  - Mapping energy delta (assembled at mapped states vs N1 donor): `Delta E_elas_mapping = -0.00016147 kNmm`, `Delta E_frac_mapping = +1.4693e-5 kNmm`, `Delta E_total_mapping = -0.00014678 kNmm` (stored separately from Hold and Advance per `CASE3-ENERGY-01`).

### N2.3 Strict Receiver Deck Validation (`N0-DECK-01`)
- File: `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/PK_C3_STAGE_N2_C1_CONSTR.inp` (SHA-256 `8E745D66EE68EFFC27468205FD56E417A18B08423B249822BFD46BF49C669690`).
- `strict_deck_valid = true`, `6,077` nodes, `6,360` physical elements, `6,076` U5 constraints, `max_dx = 0.0 mm`, `max_dy = 0.0 mm`.
- Preserves exact 8-field `FIELD=ROTATION` controls (`1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08`) in both `Step-1-Hold` (`u2 = 0.05753526875958086 mm`) and `Step-2-Advance` (`+0.01 mm` -> RIKS target `0.06753526875958085 mm`).

---

## 4. Visual Evidence Manifest (Committed & Inspected)

1. `results/figures/method_c_case3_n2/fig_n1_to_n2_mesh_refinement_comparison.png` (SHA-256 `6CBAA9741B02A79174DDFB4FE5D5568A4E11FB1612BF5A202F62E04CEDE8AE07`): Full-plate and crack-tip zoom (`(12.32, 69.75) mm`) comparing N1 (`4,671` elems) vs N2 causal conformal `F1852` receiver (`6,360` elems, core `h <= 0.112 mm < l0/2`).
2. `results/figures/method_c_case3_n2/fig_n2_f1852_marking_and_gp_transfer.png` (SHA-256 `FBD19D6E3FCD74D09AD97B54490C58A97EFC1730EE47E469FD9ABDC2DA03744B`): Left: `F1852` causal marking (`55` seeds `d >= 0.5`, `261` pass-1 marked elements); Right: Transferred Gauss-point history `H` (`22,392` GPs, `100%` coverage).

---

## 5. Offline Verification Results (Post Final Edit)

- `py -3 -u scripts/validation/run_case3_stage_n2_n3_pkg312.py --prepare-n2`: Exit `0` (regenerated manifest & readiness JSON cleanly after `hpc_controller.py` fix).
- `py -3 -m pytest tests/unit/test_case3_package312_n2_n3_hpc.py tests/unit/test_case3_package307_stage_n_offline.py -v`: `16 passed, 0 failed` (`4.93s`).
- `tests/unit/test_f1852_driver_selection.py`: `3 passed, 1 pre-existing failure` (`test_frozen_assets_and_genuine_image_hashes` fails on historical Package 34 `f42_mixed_uel.for` hash mismatch `d9c47d... != ce8d5edc...`).
- Policy & Bridge PowerShell suites (`test_agy_policy.ps1`, `test_bridge_research_contract.ps1`, `test_bridge_thesis_review.ps1`): All passed (`exit 0`, including all `49/49` bridge research-contract checks).

---

## 6. Bounded HPC Execution Proposal (N2 & Sequential N3+ Controller)

### Proposed Stage N2 Sequence (`max_submissions = 2`, `automatic_retry = false`)
Manifest: `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/M1_MC_C3_STAGE_N2_AUTHORIZATION.json` (`F9A05FC234D2810A701DBA8D1142045E1BC4726625CEB092038DF3D59EB5BAFC`)
- **Job 1 (`M1_MC_C3_STAGE_N2_DC`)**:
  - PBS: `submit_M1_MC_C3_STAGE_N2_DC.pbs` (`11A246758234598C39EF21B743853C0E205854717E513764DA49DFCEA7A45C45`)
  - Resources: `queue = entry_imfdfkmq`, `select=1:ncpus=1:mem=16gb`, `walltime=01:00:00`, serial
  - Command: `powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc/submit_M1_MC_C3_STAGE_N2_DC.pbs"`
- **Job 2 (`M1_MC_C3_STAGE_N2_SOLVE`, strictly dependent on clean `DC` PASS)**:
  - PBS: `submit_M1_MC_C3_STAGE_N2_SOLVE.pbs` (`1D6741B6F7094B13F5B10CB58E48FACB27207D0E2C6AD67DCCD27944C515F275`)
  - Resources: `queue = entry_imfdfkmq`, `select=1:ncpus=1:mem=16gb`, `walltime=08:00:00`, serial
  - Command: `powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_312_case3_n2_n3_hpc/submit_M1_MC_C3_STAGE_N2_SOLVE.pbs"`

### Sequential Multi-Cycle N3+ Proposal (`Case3SequentialCampaignController`)
- **Cycle Cap**: `max_cycles = 4` (`N2 -> N3 -> N4 -> N5`), `+0.01 mm` per cycle, max campaign budget `8` PBS jobs (`1 DC + 1 Solve` per cycle, `1 CPU / 16 GB / 1h+8h` each).
- **Mandatory Stop Conditions**: Fail-closed immediately on any datacheck error, Step-1-Hold `|Delta RF2| > 5.0%` (`> 0.208905 kN` for N2) or `|Delta u2| > 1e-6 mm`, any residual exceeding frozen bounds (`stationarity <= 1e-6`, `phi <= 1e-6`, `mech/dirichlet/rp <= 1e-7`, `MPC <= 1e-12`), any raw terminal `d` outside `[0, 1]`, any common-point healing `< -1e-7`, missing commit/GP coverage, physical plate severance (`RF2 <= 5% peak`), or reaching `cycle_cap = 4`.
- **Expected Numerical Uncertainty**: Under conformal subdivision with `0` GP fallbacks and `max |Delta lb| = 2.11e-11`, Step-1-Hold force discontinuity vs N1 (`4.178104 kN` at `u2 = 0.057535 mm`) is expected within `[-5%, +5%]` (`[3.9692, 4.3870] kN`), while separate Mapping (`-1.468e-4 kNmm`), Hold, and Advance signed energy discrepancies remain bounded pending Step-1-Hold equilibrium convergence on the refined crack-tip field.
