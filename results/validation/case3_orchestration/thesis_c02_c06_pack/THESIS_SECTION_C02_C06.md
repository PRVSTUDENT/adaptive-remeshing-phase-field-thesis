# Method C Case 3 — accepted prospective adaptive transitions C02–C06

*Evidence pack C02_C06_THESIS_READY_EVIDENCE_PACK_V1, generated 2026-12-15T12:50:09Z. All numbers are sourced from local authentic solver records; provenance and SHA-256 for every value are in `C02_C06_PROVENANCE.csv`. Quantities that do not exist locally are labelled NOT AVAILABLE and are not estimated.*

## 1. Scope and acceptance status

Five consecutive prospective transitions of the Method C Case 3 benchmark were accepted on 14–15 December 2026 through the corrected transfer workflow: **C02 (PBS 1428628), C03 (1428658), C04 (1428684), C05 (1428697), C06 (1428721)**. Each solve was preceded by a datacheck that passed with 0 errors (jobs 1428624, 1428637, 1428677, 1428696, 1428704), and each solve terminated with the Abaqus verdict *THE ANALYSIS HAS COMPLETED SUCCESSFULLY* (verified locally in all five `.sta` and `.dat` files) and the service-manager classification *COMPLETED_WITH_QUALIFIED_ADVANCEMENT* (recorded in the SM classification files). No cycle reached crack severance or complete fracture; the sequence stops at C06 (u2 = 0.11001 mm).

| Cycle | PBS job | Classification (recorded) | Accepted Step-2 increments | Cutback re-attempts | u2 terminal (mm) | RF2 terminal (kN) | LPF terminal (.dat) |
|---|---|---|---|---|---|---|---|
| C02 | 1428628.mmaster02 | COMPLETED_WITH_QUALIFIED_ADVANCEMENT | 483 | 41 | 0.070009395 | 3.028735 | 1.001 |
| C03 | 1428658.mmaster02 | COMPLETED_WITH_QUALIFIED_ADVANCEMENT | 444 | 22 | 0.080010965 | 2.665843 | 1.001 |
| C04 | 1428684.mmaster02 | COMPLETED_WITH_QUALIFIED_ADVANCEMENT | 515 | 47 | 0.090003793 | 2.186143 | 1.000 |
| C05 | 1428697.mmaster02 | COMPLETED_WITH_QUALIFIED_ADVANCEMENT | 186 | 19 | 0.10004 | 1.919412 | 1.004 |
| C06 | 1428721.mmaster02 | COMPLETED_WITH_QUALIFIED_ADVANCEMENT | 269 | 29 | 0.11001029 | 1.755735 | 1.001 |

Accepted-increment counts, cutback re-attempts and terminal values above are parsed from the local `.sta` and `.dat` files and agree with the recorded receipts (terminal RF2/u2 match the receipts to the recorded precision; `receipt_evidence_hash_verification` = all true). The `.dat`/`.sta` pair agrees on the Step-2 LPF history within the printed precision (max |ΔLPF| = C02 1.0e-03, C03 1.0e-03, C04 5.0e-04, C05 4.0e-03, C06 1.0e-03).

## 2. Force–displacement evolution (Step-2 Riks branch, authentic local .dat)

Every accepted increment of the five prospective solves is tabulated in `C02_C06_FORCE_DISPLACEMENT.csv` (1897 Step-2 rows + 5 Step-1 hold rows; each row carries the `.dat` line number, the `.sta` line, attempt number and the cumulative Riks arc parameter).

| Cycle | Step-1 hold u2 (mm) | Step-1 hold RF2 (kN) | Step-2 first u2 (mm) | Step-2 min LPF | Step-2 max RF2 (kN) | Riks arc at hold | Riks arc at terminal |
|---|---|---|---|---|---|---|---|
| C02 | 0.0600 | 3.6378 | 0.06002 | -0.0893 | 3.5989 | n/a (Step-1 static, time 1.0) | 17.1 |
| C03 | 0.0700 | 2.9939 | 0.07002 | -0.03743 | 2.9426 | n/a (Step-1 static, time 1.0) | 18.2 |
| C04 | 0.0800 | 2.6170 | 0.08002 | -0.01088 | 2.5733 | n/a (Step-1 static, time 1.0) | 18 |
| C05 | 0.0900 | 2.1539 | 0.09002 | -0.001481 | 2.1191 | n/a (Step-1 static, time 1.0) | 5.79 |
| C06 | 0.1000 | 1.8783 | 0.10002 | 0.001927 | 1.8484 | n/a (Step-1 static, time 1.0) | 8.39 |

The Step-2 RIKS branch of each cycle starts with a short back-track after the first increment (LPF becomes negative and u2 falls slightly below the hold value) before the forward advance — this is genuine solver behaviour recorded in the `.sta`/`.dat` files and is not smoothed or removed in the tables or in Fig. 1. The hold point of each cycle is the near-matched-u2 comparison point for the previous cycle's terminal state (max |Δu2| = 4.00e-05 mm; see §3).

![Figure 1](figures/fig01_force_displacement_C02_C06.png)

**Figure 1** (built from `C02_C06_FORCE_DISPLACEMENT.csv`, REAL NUMBERS): reaction force RF2 versus prescribed pin displacement u2 for C02–C06; open circles = Step-1 hold terminal, squares = Step-2 terminal; full accepted branches including the initial RIKS back-track.

## 3. Matched-load continuity at each transition

Definition: Δ = (receiver Step-1-Hold terminal RF2 at the prescribed hold u2 − donor Step-2 terminal RF2) / donor terminal RF2 × 100. Direct printed points, no interpolation. Gate: |Δ| ≤ 5 % (unchanged project gate).

| Cycle | Donor | Donor terminal RF2 (kN) | Donor u2 (mm) | Receiver hold RF2 (kN) | Δu2 (mm) | Δ derived (%) | Δ recorded (%) | ±5 % gate | Donor data status |
|---|---|---|---|---|---|---|---|---|---|
| C02 | C01 (historical HPC campaign, not a prospective job) | 3.64922 | 0.060010 | 3.6378 | -1.04e-05 | -0.314 | not recorded | PASS | cross-campaign historical record (not prospective) |
| C03 | C02 | 3.02874 | 0.070009 | 2.9939 | -9.39e-06 | -1.149 | -1.1490 | PASS | local .dat (prospective) |
| C04 | C03 | 2.66584 | 0.080011 | 2.6170 | -1.10e-05 | -1.831 | -1.8310 | PASS | local .dat (prospective) |
| C05 | C04 | 2.18614 | 0.090004 | 2.1539 | -3.79e-06 | -1.473 | -1.4731 | PASS | local .dat (prospective) |
| C06 | C05 | 1.91941 | 0.100040 | 1.8783 | -4.00e-05 | -2.141 | -2.1411 | PASS | local .dat (prospective) |

For C03–C06 the derived deviations reproduce the recorded values to the recorded number of digits (C04 −1.8310 %, C05 −1.4731 %, C06 −2.1411 % recorded; C03 −1.149 % recorded in the C03 harvest receipt). For **C02** the donor is the historical HPC Cycle-1 accepted checkpoint, which is not a prospective job; the donor-side force is taken from the separate historical campaign record (`rp_history_all_cycles.json`, cycle 1 terminal 3.6492155 kN at u2 = 0.0600104 mm) and is reported as **cross-campaign corroboration only**; with that value Δ(C02) = −0.314 %. The historical cycle-2 Step-1-Hold record (3.6377654 kN) reproduces the prospective C02 hold value (3.6377653 kN) and the historical cycle-2/3/4 terminal states reproduce the prospective C02/C03/C04 terminal states to ≤ 3×10⁻⁷ kN (see §7).

![Figure 2](figures/fig02_matched_load_continuity.png)

**Figure 2** (REAL NUMBERS; grey bar = labelled cross-campaign point for C02).

## 4. Mesh evolution

Counts below are taken directly from the five committed deck files (`PK_METHOD_C_CASE3_CYCLE2..6.inp`); physical nodes = `*NODE` count minus the reference node 999999; physical elements = CPE4 + CPE3 blocks (the same element set that the frozen UEL acts on).

| Cycle | Receiver class | Deck | Physical nodes | Physical elements (quad + tri) | Receiver mesh SHA-256 | Donor terminal state SHA-256 | Donor job |
|---|---|---|---|---|---|---|---|
| C02 | HISTORICAL_REUSE | PK_METHOD_C_CASE3_CYCLE2.inp | 8467 | 8359 (8120 + 239) | `DCE454F786FDF9FB…` | `E9062A4BB1269638…` | HPC Cycle-1 state e9062a4b… (from C3_PROSPECTIVE_INTEGRATION_AUDIT) |
| C03 | HISTORICAL_REUSE | PK_METHOD_C_CASE3_CYCLE3.inp | 10394 | 10287 (10046 + 241) | `F656BFB9CEB35C80…` | `EEDCC6778611358A…` | 1428628 C3_PROSP_C02 terminal frame |
| C04 | FRESH | PK_METHOD_C_CASE3_CYCLE4.inp | 11926 | 11841 (11556 + 285) | `C8F4FBFBE3ACDF0A…` | `177A7E2BA9CBFA96…` | 1428658 C3_PROSP_C03 terminal frame |
| C05 | FRESH | PK_METHOD_C_CASE3_CYCLE5.inp | 13911 | 13855 (13512 + 343) | `1C5E781EA51EB66B…` | `35751A7114918914…` | 1428684 C3_PROSP_C04 Step-2 terminal |
| C06 | FRESH | PK_METHOD_C_CASE3_CYCLE6.inp | 15084 | 15034 (14679 + 355) | `6DBC5EE557FF3D10…` | `E1E071818EA5D272…` | 1428697 C3_PROSP_C05 Step-2 inc186 terminal |

C02–C04 reuse the authentic historical HPC receiver meshes (recorded limitation: fresh CAE generation was unavailable offline). C05 and C06 are genuine fresh CAE-generated corridor meshes built from the accepted donor tip.

![Figure 3](figures/fig03_mesh_evolution.png)

**Figure 3** (REAL NUMBERS from deck counts).

## 5. Damage evolution and crack front

**Damage fields.** No ODB file is local. The only local damage-field evidence is the C06 terminal state extract (`C3_PROSP_C06.odb`, Step-2-Advance frame 54: nodal damage `d_nodal` for 15 085 node keys incl. the RP, 59 071 GP-history values, `max_damage` = 1.0). Its SHA-256 equals the donor-state SHA-256 recorded for C07, which identifies it as an authentic extract. For C02–C05 the damage field is **NOT AVAILABLE** (NA-01/NA-02); the only recorded damage-related scalars are the transfer statistics and the donor `max_damage` = 1.0 recorded in the C06/C07 generation records.

| C06 terminal damage statistic | Value |
|---|---|
| physical nodes | 15084 |
| mean d | 0.1567 |
| median d | 0.0502 |
| 90th percentile | 0.5811 |
| 99th percentile | 0.9983 |
| max d | 1.0 |
| nodes with d ≥ 0.50 | 1716 (11.38 %) |
| nodes with d ≥ 0.90 | 748 (4.96 %) |
| nodes with d ≥ 0.95 | 558 (3.70 %) |
| recorded transfer statistic C06 receiver d≥0.5 fraction (generation time) | 0.11343 |

![Figure 5](figures/fig05_C06_terminal_damage_histogram.png)

**Figure 5** (REAL NUMBERS, C06 only).

**Crack front.** Recorded terminal tips exist only for C04, C05 and C06 (in the generation records of the following cycles); the C06 tip was re-verified locally by the package rule (max-x node with d ≥ 0.95), reproducing the recorded coordinates to 3.2e-08 / 3.7e-08 mm (deck coordinate rounding). C02 and C03 terminal tips are **NOT AVAILABLE** (NA-03).

| Cycle terminal | tip_x (mm) | tip_y (mm) | terminal u2 (mm) | chord from notch root (10, 70) (mm) | Δ chord from previous recorded tip (mm) | Source |
|---|---|---|---|---|---|---|
| C02 | — | — | 0.07001 | — | — | NOT AVAILABLE |
| C03 | — | — | 0.08001 | — | — | NOT AVAILABLE |
| C04 | 26.1553 | 68.2985 | 0.09000 | 16.245 | — | RECORDED_IN_GENERATION_RECORD |
| C05 | 29.7898 | 67.1502 | 0.10004 | 19.994 | 3.812 | RECORDED_IN_GENERATION_RECORD |
| C06 | 32.2249 | 65.7640 | 0.11001 | 22.625 | 2.802 | RECORDED_IN_GENERATION_RECORD |

Additional derived measure at the C06 terminal state only: using the package definition (`portable_common.damage_geometry`, d ≥ 0.95, x ≥ 10 mm, bin width l0 = 0.285 mm, centroid polyline) the damaged-extent centreline length is **22.89 mm** over 78 x-bins (first centre (10.13, 69.94), last centre (32.07, 65.86)). This is a geometric diagnostic of the damaged region, not an accumulated crack-growth arc, and no crack path exists between the recorded tips.

![Figure 6](figures/fig06_crack_front_positions.png)

**Figure 6** (geometry from the corridor generator constants; only three recorded tip positions; C02/C03 labelled NOT AVAILABLE).

## 6. Energy continuity (UEL energy decomposition)

`uel_energy_balance.csv` exists locally only for C05 and C06 (rows = accepted increments + hold row, matching the `.sta` accepted-increment counts exactly: 187 = 1 + 186 and 270 = 1 + 269). For C02–C04 the file is **NOT AVAILABLE** locally (the C03 harvest receipt records it present remotely, 43 243 bytes, not downloaded).

| Cycle / row | E_elastic (kN·mm) | E_fracture (kN·mm) | E_total (kN·mm) |
|---|---|---|---|
| C05 Step-1 hold (inc 1) | 0.096927 | 0.095230 | 0.192157 |
| C05 Step-2 terminal (inc 186) | 0.096009 | 0.110820 | 0.206829 |
| C06 Step-1 hold (inc 1) | 0.093916 | 0.111982 | 0.205898 |
| C06 Step-2 terminal (inc 269) | 0.096574 | 0.123591 | 0.220166 |

Continuity (delta = (receiver hold − donor terminal)/donor terminal × 100), C06 vs C05 donor:

| Component | Δ (%) | within ±5 % |
|---|---|---|
| E_elastic | -2.18 | yes |
| E_fracture | +1.05 | yes |
| E_total | -0.45 | yes |

These derived values reproduce the recorded `C06_ENERGY_CONTINUITY_1428721.json` deltas within 4.44e-16 percentage points. Within-cycle evolution (hold → terminal): C05 E_total +7.64 %, E_fracture +16.37 %; C06 E_total +6.93 %, E_fracture +10.37 %. The C05 continuity delta (donor C04 terminal → C05 hold) cannot be computed: the C04 terminal energy row is not available locally (NA-04/NA-05).

![Figure 4](figures/fig04_energy_balance_C05_C06.png)

**Figure 4** (REAL NUMBERS, C05 and C06 only).

## 7. Cross-campaign corroboration (kept separate from the prospective evidence)

`docs/supervisor_reports/2026-12-14_case3_method_c_detailed/data/rp_history_all_cycles.json` is a historical record derived from a separate HPC Method C Case 3 campaign (ODB paths under `cost_analysis_extended/case3_method_c/`). It is **not** part of the prospective job chain; it is used only as corroboration. The prospective C02 and C03 transitions used historical receiver meshes and the historical cycle 2/3/4 terminal states reproduce the prospective terminal states:

| Prospective cycle | Historical cycle index | Historical terminal u2 (mm) | Historical terminal RF2 (kN) | Prospective terminal u2 (mm) | Prospective terminal RF2 (kN) | |Δu2| (mm) | |ΔRF2| (kN) |
|---|---|---|---|---|---|---|---|
| C02 | 2 | 0.07000940 | 3.0287354 | 0.07000940 | 3.0287353 | 4.80e-10 | 9.92e-08 |
| C03 | 3 | 0.08001097 | 2.6658430 | 0.08001097 | 2.6658430 | 4.66e-10 | 9.95e-09 |
| C04 | 4 | 0.09000380 | 2.1861427 | 0.09000379 | 2.1861428 | 2.92e-09 | 1.17e-07 |
| C05 | 5 | 0.10000443 | 1.8953536 | 0.10004000 | 1.9194119 | 3.56e-05 | 2.41e-02 |
| C06 | 6 | 0.11000033 | 1.7440114 | 0.11001029 | 1.7557352 | 9.96e-06 | 1.17e-02 |
| C02 (Step-1 hold) | 2 | 0.06000000 | 3.6377654 | 0.06000000 | 3.6377653 | 1.34e-09 | 1.08e-07 |

The historical cycle 5 (terminal 1.8954 kN at u2 = 0.1000044 mm) differs from the prospective C05 (1.9194 kN at u2 = 0.10004 mm), consistent with the recorded change of receiver class at C05 (first fresh mesh); the difference is reported, not interpreted here.

## 8. Computational cost (measured, missing parts labelled)

| Cycle | PBS job | Queue wait (s) | Exec wall (s) | Abaqus wallclock (s) | Abaqus CPU total (s) | Wall per accepted inc (s) | CPU per accepted inc (s) | Min memory est. Step-2 (MB) | DAT warnings |
|---|---|---|---|---|---|---|---|---|---|
| C02 | 1428628.mmaster02 | 3.2 | 1297.5 | 1284 | 1270 | 2.686 | 2.629 | 27 | 12 |
| C03 | 1428658.mmaster02 | 4.5 | 1483.1 | 1470 | 1450 | 3.340 | 3.266 | 29 | 12 |
| C04 | 1428684.mmaster02 | 3.7 | 2070.3 | 2058 | 2040 | 4.020 | 3.961 | 32 | 11 |
| C05 | 1428697.mmaster02 | 3.7 | 834.5 | 824 | 816 | 4.487 | 4.387 | 36 | 12 |
| C06 | 1428721.mmaster02 | 4.7 | 1338.9 | 1327 | 1310 | 4.977 | 4.870 | 38 | 12 |

Notes: queue wait = launch epoch in `exec_record` minus `HPC_JOB_LEDGER.csv` Submit_Time; exec wall is the guarded-wrapper measurement; Abaqus wallclock/CPU come from the `JOB TIME SUMMARY` of each `.dat`; the memory figure is Abaqus' own minimum-memory *estimate*, not a measured resident set. PBS `resources_used_*` accounting exists only for C03 (walltime 00:24:47, cput 00:24:25, mem 1 251 320 kb, host mnode098/0; from the C03 harvest receipt) — for the other four cycles this is NOT AVAILABLE (NA-07/NA-08). All solves were 1 CPU, 16 GB request, serial.

## 9. What is NOT available or unverified (must be quoted as such)

* **NA-01 — Per-increment / element-mean SDV (damage) fields for C02..C06 terminals** (C02, C03, C04, C05, C06): No ODB files are local (C3_PROSP_C0x.odb remain remote; C03 attempt listing records C3_PROSP_C03.odb = 385,406,248 bytes remotely). No ODB field export exists locally except the C06 terminal state extract.
* **NA-02 — Damage field for C02/C03/C04/C05 terminal states; element-mean SDV series over increments** (C02..C05 (and increment series for C06)): Only the C06 terminal extract (d_nodal, h_gp) is available locally; no per-increment ODB history for any cycle.
* **NA-03 — Crack tip / crack path for C02 and C03 terminal states** (C02, C03): Neither PROSPECTIVE_C03_GENERATION_RECORD.json nor PROSPECTIVE_C04_GENERATION_RECORD.json records a donor tip (C04 record has donor_step_increment_frame with frame_idx/step_time/terminal_u2 only).
* **NA-04 — uel_energy_balance.csv for C02, C03, C04** (C02, C03, C04): Not downloaded to the local repo. The C03 rich solve receipt attempt_listing records uel_energy_balance.csv present remotely (43,243 bytes); no local copy exists for C02/C04.
* **NA-05 — C05 energy continuity delta (donor C04 terminal vs C05 Step-1 hold)** (C05): Requires C04 terminal energy row from C04 uel_energy_balance.csv (NA-04).
* **NA-06 — C02 matched-load continuity donor-side reaction force in the prospective chain** (C02): C02 donor is the historical HPC Cycle-1 accepted checkpoint; the prospective receipts record no donor RF2. A cross-campaign historical record (rp_history_all_cycles.json cycle 1 Step-2-Advance terminal: 3.6492155 kN @ u2=0.0600104 mm) is reported separately and labelled CROSS_CAMPAIGN_CORROBORATION.
* **NA-07 — Shared-memory/OS-level peak memory (RSS) per solve** (C02..C06): Only Abaqus 'MINIMUM MEMORY REQUIRED' estimates in the .dat and (C03 only) PBS resources_used_mem=1251320 kb are available. No memory time series exists locally.
* **NA-08 — PBS resources_used_* accounting blocks for C02, C04, C05, C06** (C02, C04, C05, C06): Only the C03 harvest record contains qstat_historical (walltime 00:24:47, cput 00:24:25, mem 1251320kb). Other cycles have exec_record wall_s and Abaqus JOB TIME SUMMARY only.
* **NA-09 — Committed UEL GP history provenance** (C02..C06): All generation records classify transferred GP history as trial-proxy (extractor h_gp from ODB SDV at terminal frame); authentic committed UEL history was not independently recovered. C02 record only asserts committed_gp_history_present_in_donor=true without a classification field.
* **NA-10 — Fixed-mesh severance reference / complete fracture** (whole Method C Case 3 sequence): No cycle reached severance (C07 generation record records tip 32.2249 mm < hole and severed=false). Recorded gap.
* **NA-11 — Fresh-mesh generator code identity for C05/C06** (C05, C06): Generation records quote generator_code_sha256 18491f56...; the local scripts/remeshing/generate_case3_adaptive_corridor_mesh.py hash is d9e5687b... (not equal). The exact generator used on the login node is not present locally.
* **NA-12 — C07 severance reference hole_center_x_mm = 38.0 vs generator CENTRAL_HOLE_X = 36.5** (C07 record only (outside pack scope, noted for consistency)): PROSPECTIVE_C07_GENERATION_RECORD.json severance_evaluation uses hole_center_x_mm=38.0; the corridor generator / case3 portable config define central hole x=36.5, r=10 (near edge x=26.5). Reconciled nowhere in local evidence.
* **NA-13 — B45K matched-displacement reference comparison** (priority_1 (outside this pack)): B45K standalone solve not yet executed (ORCH48 priority_0 item 1).

## 10. Definitions, identities and provenance

* LPF is the Riks load proportionality factor, not the cumulative arc parameter. The `step_time_LPF` donor-identity fields of the recorded generation records are actually the cumulative RIKS arc-length parameter (explicitly corrected in the C07 closure record); this pack keeps the two quantities separate (`lpf_terminal_dat` vs `riks_arc_total_terminal`). As a check, the recorded donor-identity arc values (18.2449 / 18.0411 / 5.7851 / 8.3881 for C03 / C04 / C05 / C06) match the `.dat` TOTAL ARC LENGTH printed at each terminal increment (18.2 / 18.0 / 5.79 / 8.39; the `.dat` prints only ~3 significant figures).
* Every quoted value is one row of `C02_C06_PROVENANCE.csv` with status, source file, SHA-256 and field/line basis; every input file is in `C02_C06_PROVENANCE_FILES.csv`.
* Integrity: all 25 local solve-evidence files match the SHA-256 recorded in the corresponding solve receipts; the C05/C06 uel_energy_balance.csv copies match their recorded hashes; the C06 terminal-state copy matches the recorded C07 donor hash.
* No UUID is asserted; cycle identities are the PBS job ids and SHA-256 hashes quoted throughout.

### Figure production status

| Figure | File | Data basis | Status |
|---|---|---|---|
| Force-displacement of accepted prospective cycles C02–C06 | `results/validation/case3_orchestration/thesis_c02_c06_pack/figures/fig01_force_displacement_C02_C06.png` | C02_C06_FORCE_DISPLACEMENT.csv (parsed from the five local .dat files) | REAL_NUMBERS |
| Matched-load continuity C02–C06 | `results/validation/case3_orchestration/thesis_c02_c06_pack/figures/fig02_matched_load_continuity.png` | C02_C06_MATCHED_LOAD_CONTINUITY.csv (RF2 values from local .dat; C02 donor from cross-campaign historical record) | REAL_NUMBERS_WITH_LABELLED_CROSS_CAMPAIGN_POINT |
| Mesh evolution C02–C06 (nodes, elements from deck files) | `results/validation/case3_orchestration/thesis_c02_c06_pack/figures/fig03_mesh_evolution.png` | C02_C06_MESH_EVOLUTION.csv (counts from the five .inp decks in prospective_prep/) | REAL_NUMBERS |
| UEL energy balance / continuity for C05 and C06 | `results/validation/case3_orchestration/thesis_c02_c06_pack/figures/fig04_energy_balance_C05_C06.png` | C02_C06_UEL_ENERGY_BALANCE.csv (rows copied from the scratchpad copies whose sha256 equal the recorded remote hashes) | REAL_NUMBERS (C02–C04 energy rows NOT AVAILABLE) |
| C06 terminal nodal damage distribution | `results/validation/case3_orchestration/thesis_c02_c06_pack/figures/fig05_C06_terminal_damage_histogram.png` | C06 terminal state extract d_nodal (15084 physical nodes) + CYCLE6 deck mesh | REAL_NUMBERS (C02–C05 damage fields NOT AVAILABLE) |
| Recorded terminal crack-tip positions C04–C06 on the Case 3 geometry | `results/validation/case3_orchestration/thesis_c02_c06_pack/figures/fig06_crack_front_positions.png` | Geometry constants from scripts/remeshing/generate_case3_adaptive_corridor_mesh.py (PLATE 65×120, notch a=10 at y=70, central hole (36.5,51,r10), pin holes); tips from generation records | REAL_NUMBERS (only three recorded tip positions exist; no crack path between them) |

All six figures were produced by matplotlib in this operation from the real numbers in the CSVs; no curve, interpolation or synthetic point was added.
