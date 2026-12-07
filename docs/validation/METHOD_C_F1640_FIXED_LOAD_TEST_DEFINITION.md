# Method C `F1640` Non-Executable Fixed-Load Test Definition & Review Packet (`CP02 -> C6`)

**Definition ID:** `METHOD-C-F1640-FIXED-LOAD-TEST-DEFINITION-20261207`  
**Task / Goal:** `F1640-METHOD-C-CP02-C6-CONTROLLED-EXPERIMENT-QUALIFICATION` under `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`; 19 November 2026 Method C `C5 -> C6` priority directive preserved)  
**Predecessor Review:** `HND-METHODC-C5-C6-AUDIT-20261207-001` (matching UI-bridge `APPROVE` at commit `21972c1e146e6c2eeb3a7c8a1705a528765e3378`, `master_goal_status = OPEN`; **confers ZERO signed cryptographic dispatcher provenance and ZERO HPC execution authority**)  
**Companion Machine-Readable Definition:** [method_c_f1640_fixed_load_test_definition.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_f1640_fixed_load_test_definition.json)  
**Supporting Conservation & Stationarity Audit:** [METHOD_C_C5_C6_TRANSFER_CONSERVATION_AND_STATIONARITY_REPORT.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_C5_C6_TRANSFER_CONSERVATION_AND_STATIONARITY_REPORT.md) & [c5_c6_transfer_conservation_and_stationarity_audit.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/c5_c6_transfer_conservation_and_stationarity_audit.json)

---

## 1. Non-Executable Scope & Governance Status

- **Strictly Non-Executable Specification (Definition-Time Snapshot):** At definition time (`HND-METHODC-F1640-DEF-20261207-001`), `0` executable `.inp` decks were created or modified, `0` `.pbs` / `.sh` scripts were created or modified, and `0` HPC packages were staged (`0` solver runs executed, `0` PBS submissions, `0` shared-engine edits, `0` frozen-UEL edits, and `0` claims of HPC submission approval).
- **Subsequent Package Cross-Reference (`GAP-F1640-07`):** Following `HND-METHODC-F1640-DEF-20261207-001` (`APPROVE`), the standalone offline candidate package [294_f1640_c6_cp02_held_load_r1](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/PACKAGE_MANIFEST.json) was built (`5` `.inp` decks, `1` `.pbs` script, `1` `run_datacheck.sh`, Option A at `Node 7685`, `0` solver runs, `0` PBS submissions); see [METHOD_C_F1640_PACKAGE_BUILD_AND_DRY_RUN_REPORT.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_F1640_PACKAGE_BUILD_AND_DRY_RUN_REPORT.md) and `subsequent_package_build_cross_reference` in the companion JSON.
- **Causal Evidence Status:** **`PLANNED`** (offline `t_0` transferred integrals and `(d_0, H_0)` KKT probes are measured; coupled Abaqus `Outer 1` `u_1` and multi-iteration trajectory on `C6` from `CP02` remain unexecuted).
- **Load Advance Policy:** **`0.0` nm forward advance** (`u_y = 0.0018653125442191958` mm held fixed, matching `CP02`). Per `HND-METHODC-C5-C6-AUDIT-20261207-001`, the exploratory `+5 nm` forward-increment option is **NOT accepted**.
- **No Donor Substitution:** `CP03` (`1419566.mmaster02`, `u_y = 0.0018703125442191958` mm) is **retired as a stationary donor** (`195` free nodes, `max |Delta d| = 5.270584e-4` from `driver_package167_c5_continuation.py:257` stale `CP02` `.inc` defect) and is **never** substituted for `CP02`; historical `1419566` / `1420353` / `1420429` failure evidence is preserved verbatim.

---

## 2. Exact Source Hashes, Donor Cutoff, and Receiver Definition

| Role | Repository-Relative Path | SHA-256 (Upper) |
| :--- | :--- | :--- |
| **Frozen UEL** | [f42_mixed_uel.for](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for) | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` |
| **C5 Donor Mesh** | [P173_MECHANICAL_DC.inp](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp) | `2357A16B0FE73461B1B2F2F3D6273F62967ED7B4849896B35C79B1FA8926AF84` |
| **C6 Receiver Mesh (DC)** | [P171_MECHANICAL_DC.inp](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_MECHANICAL_DC.inp) | `D86C2798164EFD9A9896B37C2E5D32081863A7E7ED89F323B13E164015F04780` |
| **C6 Receiver Mesh (Main)** | [M1_C6_PACKAGE171_R12_C3_0_ADAPTIVE_REEQUILIBRATION.inp](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/M1_C6_PACKAGE171_R12_C3_0_ADAPTIVE_REEQUILIBRATION.inp) | `4CF715F57FF30D2B5F9B0D6064169BF44C67D5051DD924BF889CFC8BCE54BDAC` |
| **CP02 `u_0` (committed)** | [nodal_displacements_initial.csv](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv) | `D7761BE149D26A65C2EBBE87C70C002635CE4F05A6E5E04686C04B45A0824BB4` |
| **CP02 `d_0` (committed)** | [nodal_phase_field_initial.csv](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv) | `3B640A8B70DFB4D8C49D36ACDC3853AC3683A6155377ECE02C78DD7D1C0468CE` |
| **CP02 `H_0` (committed)** | [initial_conditions_solution.inc](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc) | `0C9D7DF05CA1FCF2FD1A0EC850210A999FD91F0034981036285249CF75B23197` |
| **CP02 Acceptance Report** | [package163_r3_c5_continuation_acceptance_report.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/package163_r3_c5_continuation_acceptance_report.json) | `C5F68CF5FF2C2F9F384235DE23ACD1DFDB550E632D13A33CEABBEC7A766D72A7` |
| **CP02 Outer-235 Prep Receipt** | [preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json) | `15932A297E4BAE6BD068D5517C8874DD3415FB74332910F4D4E349541A432C85` |
| **P169 Reference A Eval** | [package169_reference_evaluation.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/mode1_f1597/package169_reference_evaluation.json) | `9D8FB532E1884C429BABE28E835C8870234E54FB214B8A943B1292514DED3C4B` |
| **GP Transfer Operator** | [isoparametric_gp_transfer.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/state_transfer/isoparametric_gp_transfer.py) | `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1` |
| **Nodal Spatial Mapper** | [c3_int_to_c4_spatial_mapping.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/state_transfer/c3_int_to_c4_spatial_mapping.py) | `109B01623F2C24FE1B66C17F62812D575FEFB72AB700F8979B829B85D2DDBBD8` |
| **PDAS Base Solver** | [driver_package146_147_pdas_continuation.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/state_transfer/driver_package146_147_pdas_continuation.py) | `9EDE833668340A41AD590CB2387F8CB72A6C9C63DE9DF6B2185A3CABD1B21265` |
| **R12 Driver Ref (untouched)** | [driver_package171_r12_c6_coupled_pdas.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/state_transfer/driver_package171_r12_c6_coupled_pdas.py) | `17C064184A569019E7A2BC72B7880C7F3404B0A9E92C37B2D04F4BE3BAAC7166` |
| **Anderson Module** | [anderson_acceleration.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/state_transfer/anderson_acceleration.py) | `57D004E81F97B504FD185C22AF1EB1F9176A9BEFBB6D485B0D1056AE4A44A3EE` |
| **ODB Extractor** | [extract_package148_iteration.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/extract_package148_iteration.py) | `4EB4B445A6CC35650A6E3A14FA79B48FDF37B4AE1E27BDFC1499C751DF403CEC` |
| **F1640 Task Definition** | [F1640-METHOD-C-CP02-C6-CONTROLLED-EXPERIMENT-QUALIFICATION.json](file:///D:/Master%20thesis/Adaptive%20remeshing/project_coordination/task_definitions/F1640-METHOD-C-CP02-C6-CONTROLLED-EXPERIMENT-QUALIFICATION.json) | `D39B96226932CF06AEA618505CDC701D522E289D49A1A48AAAA3F1983A29045B` |

- **Optional Untracked Local Checkpoints (not relied on for clean-checkout reproducibility):** `converged_checkpoint_02.json` (`8201D8200A12C8A493ABA8550DA7D66DB9301C2389A9EA1409BCB5B9E57B4FEA`, verified `0.0` diff vs committed `167_*` CSV/`.inc`) and `c5_forward_continuation_summary.json` (`C3149B088E0221B1490F967ECB5FFDF15684508925AC35F0AF7893F8C86ED8F4`).
- **Causal Cutoff:** `CP02` (`1419499.mmaster02`, `P163-R3`) converged terminal state at `Outer 235`, `u_y = 0.0018653125442191958` mm on `C5` (`12,996` CPE4, `13,278` nodes, `51,984` GPs, `53` seam pairs), mapped onto `C6` (`P171-R12`, `15,252` CPE4, `15,559` physical nodes + `RP 999999`, `61,008` GPs, `96` seam pairs) with zero future-frame or post-cutoff data.

---

## 3. Donor Baselines, Declared Uncertainties, and Unresolved Scientific/Dependency Choices

### 3.1 `CP02` (`1419499.mmaster02`) Baseline & Uncertainty
- **Reaction Force:** `RF2 = 0.17944329015383154` kN (acceptance report 6-sig-fig `0.179443` kN). Passes `Package 169 Reference A` (`1419543.mmaster02`, `0.18291074` kN) at **`1.896% <= 2.0%`** (having previously failed older `C4-R6` `0.18346779` kN at `2.194% > 2.0%`).
- **Reconciled Energy Baseline (`GAP-C5C6-01`):**
  - **UEL-Consistent Baseline (frozen-UEL Q4 quadrature over committed `167_*` ICs):** `E_el = 1.67358823e-4` kN*mm, `E_frac = 5.81417903e-5` kN*mm, `E_tot = 2.25500613e-4` kN*mm (`int_H = 3.28404501e-4` kN), matching local `1419499` runtime summary (`1.6735891e-4` / `5.8141702e-5` / `2.25500612e-4`) to `< 1.6e-6` relative and committed `CP03` clamped-`d` `E_frac` (`5.814179e-5`) to `3.1e-13` kN*mm; passes `Package 169 Reference A` (`2.2511709e-4` kN*mm) at **`+0.171% <= 2.0%`**.
  - **Preserved Acceptance-Report Split (`UNRESOLVED`):** `package163_r3_c5_continuation_acceptance_report.json` reports `E_el = 0.000170977`, `E_frac = 5.4524e-5`, `E_tot = 0.000225501` (`+/-3.618e-6` kN*mm offset vs UEL quadrature, matching sum). Its `5.4524e-5` equals `Package 169 Reference A` `E_fr` (`5.4524172e-5`) rounded to 5 sig figs (`0.000225501 - 5.4524e-5 = 0.000170977`), but because no committed generator script exists, its production path is classified **`UNRESOLVED`** and never forced to match.
- **Stationarity Margin & Linearization Limits (`GAP-C5C6-03`, `GAP-C5C6-04`):**
  - `CP02` has `0` PDAS free nodes and `0.0` exact free-solve `Delta d`, with `kkt_dual = 9.97937e-10` kN*mm (`1000x` below `1e-6` KKT tolerance, **only `0.21%` below the `EPS/C = 1e-9` active-set threshold**).
  - Offline `psi(u_0) > H_0` `INDICATIVE_ONLY_NOT_A_CAUSE` applies to `t_0` only (`GAP-C5C6-04`); fixed-`(d_0, H_0)` PDAS probes release `1,300..1,302` free nodes on `C6` (`max |Delta d| ~ 7.25e-3..7.55e-3`) and cannot predict whether coupled Abaqus `Outer 1` `u_1` relaxation stabilizes or propagates under `CP02`.

### 3.2 Unresolved Choice: `Node 7685` Symmetry-Line Mapping (`GAP-C5C6-05`)
Scanning all `15,559` C6 nodes confirms `Node 7685` at `(0.04025, 0.050)` mm is the **unique** node where containing C5 donor elements differ (`|Delta u_x| = 1.3733e-5` mm, `|Delta u_y| = 3.1206e-4` mm, `|Delta d| = 4.3412e-3`). Because `7685` touches **4** C6 elements (`7499`/`7500` `LOWER`, `7623`/`7624` `UPPER`), it has no self-evident same flank. Three reproducible geometry-specific options are submitted for independent selection (none assumed here):

| Option | Rule at `Node 7685` | `u_y(7685)` [mm] / `d(7685)` | `Delta E_el` / `Delta E_tot` vs `CP02` | Peak `psi_e^+(u_0)` [kN/mm^2] (`elem`) | `(d_0, H_0)` Free Nodes / `max |Delta d|` | Single-Host Mapper Impact |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Option A** | `min(host_eid)` (`LOWER 6437`, `P171-R12` / `nx=50`) | `8.1000e-4` / `0.64846` | `+1.1269%` / `+0.8368%` | `230.68` (`UPPER 7623` GP 2; `6,689` @ `nx=50`, `6,696` @ `nx=120`) | `1,301` / `7.5050e-3` (`7562`) | Deterministic sort only; asymmetric `LOWER` pick |
| **Option B** | `max(host_eid)` (`UPPER 6551`, `nx=120`) | `1.1221e-3` / `0.64412` | `+1.1415%` / `+0.8470%` | `259.93` (`LOWER 7499` GP 3, `6,696` GPs) | `1,300` / `7.2504e-3` (`7812`) | Deterministic sort only; asymmetric `UPPER` pick |
| **Option C** | `symmetric_mean` of `{6437, 6551}` | `9.6603e-4` / `0.64629` | **`+0.6814%`** / **`+0.5058%`** | **`87.90`** (`LOWER 7499` GP 3, `6,700` GPs) | `1,302` / `7.5521e-3` (`7562`) | Restores `y=0.050` symmetry & cuts spike `~3x`, but changes single-element nodal rule |

### 3.3 Clean-Checkout Driver & Artifact Bindings (`GAP-C5C6-07`, Untouched Here)
Before any future approved executable `F1640` package build, the package-build specification must also resolve two pre-existing bindings in `driver_package171_r12_c6_coupled_pdas.py` (`17C06418...`, untouched here): (a) line 56 imports untracked `c4_to_c5_spatial_mapping.py` (`GAP-TRI-08`) instead of committed `c3_int_to_c4_spatial_mapping.py`, and (b) lines 65–68 and 264 hardcode `CP03` donor reference globals (`0.17992419` kN / `0.00022639903` kN*mm / `0.0018703125` mm) rather than reading `CP02` (`0.17944329` kN / `0.00022550061` kN*mm / `0.0018653125` mm) from package metadata.

---

## 4. Input Validation Methodology (Pre-Build / Pre-Execution Design)

1. Pin SHA-256 of frozen UEL (`CE8D5EDC...`), `C5` and `C6` decks, `CP02` ICs, transfer operators, driver, and extractor; verify clean-checkout tracking via `git ls-files` (`0` reliance on untracked `GAP-TRI-08`/`GAP-TRI-10`).
2. Verify `CP02` inputs (`13,278` nodes, `51,984` GPs) match `converged_checkpoint_02.json` (`0.0` diff) and pass `0`-free-node stationarity.
3. Verify `C6` mesh (`15,252` CPE4, `15,559` physical nodes + `RP 999999`, `61,008` GPs, `96` seam pairs) and `N_RP` held displacement `u_y == 0.0018653125442191958` mm (`0.0` forward advance).
4. Verify `100%` node/GP transfer coverage (`0` rejected, `0` slit-flank violations), `0 <= d_0 <= 1`, `H_0 >= 0`, `>99%` intra-element nonuniform `H_0` elements, initial conservation (predeclared `|Delta E_tot| <= 2%`; **proposed** pre-build transfer diagnostic check `|Delta int_H| < 0.01%` [not an existing predeclared acceptance gate]), and deterministic reproduction of the selected `Node 7685` option (`A`, `B`, or `C`). (`SpatialIndex2D(nx=50)` vs `(nx=120)+Option A` reorders shared-edge candidates to `<=4.34e-19` mm `u` / `<=2.22e-16` `d` roundoff, shifting strict `psi>H0` count between `6,689` and `6,696` across `245` near-threshold GPs at zero physical impact.)
5. Only after independent review approves the unresolved choices and authorizes a separate executable package-preparation task: run deck assembly + schema/dry-run validation (`0` solves), then separate datacheck/1-job PBS qualification (`1 CPU, <= 16 GB, <= 8 h, max_outer = 140, automatic_retry = false`; historical `1420429` runtime `01:20:20` walltime).

---

## 5. Predeclared Thresholds & Quantitative Comparison Table

**Predeclared Thresholds (`P163`/`P171-R12`):** `|Delta RF2| <= 2.0%` (`<= 5.0%` legacy `P146`/`P158`), `|Delta E_tot| <= 2.0%`, `Delta d <= 1.0e-5`, `Delta u <= 1.0e-9` mm, `Delta H <= 1.0e-4` kN/mm^2, `KKT <= 1.0e-6`, `healing >= -1.0e-6`.

| Case / State | Mesh | `u_y` [mm] | `RF2` [kN] (`Delta%`) | `E_tot` [kN*mm] (`Delta%`) | `int H` [kN] | `(d_0,H_0)` Free / `max |Delta d|` or `Delta d` | Causal Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`CP02` (`1419499`, `O235`)** | `C5` | `0.00186531` | `0.179443` (`+1.90%` vs Ref A) | `2.25501e-4` (`+0.17%` vs Ref A) | `3.28405e-4` | `0` / `1.48e-6` (`O235`, `preparation-0758057d`) | `VERIFIED_DONOR` |
| **`F1640` Opt A (`t_0`, `6437`)** | `C6` | `0.00186531` | `PLANNED` | `2.27388e-4` (`+0.837%`) | `3.28394e-4` | `1,301` / `7.505e-3` (`d_0,H_0`) | `OFFLINE_T0_U1_PLANNED` |
| **`F1640` Opt B (`t_0`, `6551`)** | `C6` | `0.00186531` | `PLANNED` | `2.27411e-4` (`+0.847%`) | `3.28394e-4` | `1,300` / `7.250e-3` (`d_0,H_0`) | `OFFLINE_T0_U1_PLANNED` |
| **`F1640` Opt C (`t_0`, `mean`)** | `C6` | `0.00186531` | `PLANNED` | `2.26641e-4` (`+0.506%`) | `3.28394e-4` | `1,302` / `7.552e-3` (`d_0,H_0`) | `OFFLINE_T0_U1_PLANNED` |
| **`F1640` (`Outer 1..140` `u_1`)** | `C6` | `0.00186531` | `PLANNED` | `PLANNED` | `PLANNED` | `PLANNED` | **`PLANNED`** |
| **Legacy `CP03` (`1419566`, `O2`)** | `C5` | `0.00187031` | `0.179924` | `2.26399e-4` | `3.29420e-4` | `195` / `5.271e-4` | `RETIRED_FAILURE` |
| **Legacy `1420429` (`P174 O1`)** | `C6` | `0.00187031` | `0.180578` (`+0.364%`) | `2.27012e-4` (`+0.271%`) | `3.33674e-4` | `1,471` / `9.428e-3` (`FAIL`) | `HISTORICAL_FAILURE_LEG` |
| **Legacy `1420429` (`P174 O140`)** | `C6` | `0.00187031` | `0.096835` (`-46.18%` `FAIL`) | `2.20237e-4` (`-2.72%` `FAIL`) | — | `15,493` / `7.624e-3` (`FAIL`) | `NONCONVERGED_FAIL` |
| **Legacy `1420353` (`P173 O140`)** | `C5` | `0.00187031` | `0.139942` (`-22.22%` `FAIL`) | — | — | `Delta d = 1.163e-2` (`FAIL`) | `NONCONVERGED_FAIL` |
