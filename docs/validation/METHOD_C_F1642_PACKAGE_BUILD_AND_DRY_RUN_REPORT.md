# Method C `F1642` (`CP02 -> C6`, Option C Symmetric Mean, 3-Layer `UMATELEM` `SDV`) Offline Package Build & Dry-Run Report

- **Candidate / Job ID:** `F1642_C6_CP02_HELD_LOAD_OPT_C`
- **Package Directory:** `models/pandey_kumar_mode1/295_f1642_c6_cp02_held_load_opt_c_r1/` (separate test copy; `294_f1640_c6_cp02_held_load_r1/` untouched)
- **Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)
- **Authorization Boundary:** **100% OFFLINE BUILD & DRY-RUN ONLY** (`0` Abaqus solver runs, `0` datachecks, `0` PBS submissions, `0` edits to frozen UEL `CE8D5EDC...`, shared engines, package `294`, or opdef `registration_status`, `0` fabricated dispatcher receipts; `GAP-F1640-10` preserved OPEN).
- **Predecessor Validated Review:** `HND-METHODC-F1640-DIAG-20261207-001` (`APPROVE`, `6844314BBCBC9713...`, directing offline-only F1642 package build).

---

## 1. Scientific Isolation & Single-Variable Design vs Package `294` (`1426465.mmaster02`)

1. **Identical Donor, Load, GP History & Controls:**
   - Donor: stationary `C5` Checkpoint 02 (`1419499.mmaster02`, `u_y = 0.0018653125442191958` mm, `0.0` nm forward advance, `RF2 = 0.17944329015383154` kN, `E_el = 0.00016735882313260867` kN·mm, `E_frac = 5.814179030755405e-05` kN·mm, `E_tot = 0.00022550061344016271` kN·mm, `0` `C5` KKT exact-free-solve nodes).
   - Controls: frozen UEL `f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`), `1` CPU serial / `16` GB / `8` h / `--max-outer 140` / `--no-anderson`, damped Picard `0.50 -> 0.85` / `1.00 -> 0.85`, `max_submissions = 1`, `automatic_retry = false`.
2. **Single Scientific Variable Changed — Node `7685` Option C Symmetric Mean:**
   - Mapper basis (`GAP-F1640-DIAG-01`): identical unmodified single `SpatialTransferMapper(nx=50)` base map for all `15,558` other nodes (byte-identical/value-identical to `294`), overriding **only** unique symmetry-line tie Node `7685` `(0.04025, 0.050)` to the exact arithmetic mean of C5 lower host `6437` and upper host `6551`:
     - Lower host `6437` (Option A / `294`): `u = (-4.44967564659109506e-04, 8.09995713358362818e-04)` mm, `d = 6.48462622759282570e-01`
     - Upper host `6551` (Option B): `u = (-4.31234540181860029e-04, 1.12206039172516492e-03)` mm, `d = 6.44121398875505680e-01`
     - **Option C Symmetric Mean (`F1642`)**: `u = (-4.38101052420484768e-04, 9.66028052541763869e-04)` mm, `d = 6.46292010817394180e-01`
   - All `61,008` GP histories `H_0` (`initial_conditions_solution.inc`) are bitwise identical to `294`.
3. **Diagnostic Instrumentation Upgrade (`GAP-F1640-EXEC-04` — ODB `SDV` Output):**
   - Adds the verified zero-stress 3rd companion visualizer layer (`*Element, type=CPE4, elset=UMATELEM`, IDs `30505..45756 = 2*15252 + eid`; `*Solid Section, elset=UMATELEM, material=COMPANION_UMAT`; `*User Material, constants=3` -> `210.0, 0.3, 15252.0`; `*Depvar` -> `20`) and requests `*Element Output, elset=UMATELEM -> SDV` across all 5 `.inp` decks and every driver-synthesized subproblem deck, exercising `SUBROUTINE UMAT` (lines 839–907) already compiled in frozen `f42_mixed_uel.for` (`SDV1=d`, `SDV2=H`, `SDV14=d`, `SDV15=g(d)`, `SDV16=H`, `SDV17=E_frac`, `SDV18=E_elas`, `SDV19=psi_f`, `SDV20=psi_e`) with zero edits to the UEL and zero residual stress (`STRESS=0`, `SSE=0`, `DDSDDE_ii=1e-11`).

---

## 2. Offline `t_0` Transfer Verification & Clarifications (`GAP-F1640-DIAG-01..03`)

| Quantity | `F1642` (`295`, Option C, `nx=50`) | Reviewed Matrix Target | Status |
| :--- | :---: | :---: | :---: |
| Mapped physical nodes / rejected / slit violations | `15559` / `0` / `0` | `15559` / `0` / `0` | PASS |
| Nonuniform GP history elements | `15252` (`100.00%`) | `> 99%` | PASS |
| `E_el` drift vs `CP02` | `+0.6814%` | `+0.681%` | MATCH |
| `E_frac` drift vs `CP02` | `+0.0003%` | `+0.0003%` | MATCH |
| `E_tot` drift vs `CP02` | `+0.5058%` | `+0.5058%` (`<= 2%`) | MATCH |
| `int_H` drift vs `CP02` (proposed diagnostic) | `-0.003319%` | `-0.0033%` | MATCH |
| `psi_max` [kN/mm²] | `87.90` (`87.899154`) | `87.90` | MATCH |
| `psi > H_0` exceeding GPs (`nx=50` base map) | `6693` | `6693` (`nx=50`) | MATCH |
| `t_0` KKT exact-free-solve PDAS free nodes | `1302` | `1302` | MATCH |
| `t_0` exact free solve `max |dd|` | `7.5521e-03` | `7.5521e-03` | MATCH |

- **`GAP-F1640-DIAG-01` (Mapper Basis Explicit):** This package uses the single `SpatialTransferMapper(nx=50)` base map with only Node `7685` overridden to Option C, yielding `6,693` exceeding GPs (vs `6,700` under `nx=120` in the `F1640-DEF` audit, differing by 7 near-threshold GPs with `|psi - H_0| <= 5.3568e-15` kN/mm²).
- **`GAP-F1640-DIAG-02` (PDAS Free-Node Terminology Footnote):** Throughout the `C5 -> C6` stationarity audits and this package manifest, `"0 C5 PDAS free nodes"` for `CP01`/`CP02` denotes the **KKT exact-free-solve stationarity count** (nodes that move when irreversibility bounds are released at fixed `H`), whereas the committed `CP01` driver summary field `pdas_free_nodes_count = 11,428` denotes the **driver active-set bookkeeping partition** (`1,850` active + `11,428` free = `13,278` C5 nodes). Both numbers are exact under their respective definitions.
- **`GAP-F1640-DIAG-03` (Diagnostic Capacity `RF2_est` Basis):** The indicative `1426465` capacity estimate `RF2_est = 0.17077` kN in the offline diagnostic was scaled from the `1426465` Outer-1 measured `RF2` (`0.180096` kN); scaling from the `CP02` donor `RF2` (`0.179443` kN) yields `0.17016` kN (`0.36%` basis difference, immaterial to the order-of-magnitude estimate).

---

## 3. Predeclared Acceptance Thresholds & Governance Status

- **Predeclared Physical Acceptance Gates (for any future reviewed execution):**
  `Delta d <= 1e-5`, `Delta u <= 1e-9` mm, `Delta H <= 1e-4` kN/mm², `KKT <= 1e-6`, **strict all-outer raw healing `>= -1e-6`** (every outer iteration checked, not final outer alone), `|Delta RF2| <= 2%`, `|Delta E_tot| <= 2%` vs `CP02` (`0.17944329` kN, `0.00022550061` kN·mm), plus ODB `UMATELEM` `SDV1/SDV14/SDV17/SDV18` verification.
- **Offline Dry-Run Checks:** All checks PASSED (`pinned_sources_verified = 17`, `lf_newlines_verified = True`, `driver_load_verified = True`, `driver_deck_mech_phase_synthesis_verified = True`, `umatelem_sdv_verified_all_decks = True`, `smoke_import_returncode = 0`, `mode1_gate_schema_valid = True`, `mode1_gate_manifest_sha256 = 9952369cec8f8dccf127fe310e2f7cf612a71d5ce23e8ef734c79c18e8360408`, `pbs_dual_channel_directives_present = True`).
- **`GAP-F1640-10` Preserved OPEN:** No datacheck or PBS submission is authorized by this offline build. Any future execution requires BOTH independent review approval of this package AND repair or explicit user governance decision on `GAP-F1640-10`.

---

## 4. Complete 18-File Package Manifest (Deterministic SHA-256)

| File | Size [B] | SHA-256 |
| :--- | :---: | :--- |
| `F1642_C6_CP02_HELD_LOAD_OPT_C.inp` | `2920827` | `688C956C625EEF1458DF83A2F4A1FB691B43861445DAAA354B61E164505B3723` |
| `F1642_ITER1_MECH.inp` | `2920612` | `998E79B772B78EC48FE761D8EA17470088D095318BE02DDC5D63239FE96DE147` |
| `F1642_ITER1_PHASE.inp` | `4016655` | `98DDF6D5760912C4278D8A1E3D19DD388344C60733299DC334BE8DA380906975` |
| `F1642_MECHANICAL_DC.inp` | `2920585` | `F0499C59EFF3110C2692C81B4F98CDC3A5C3FA72DD794D96F449A50474DBF7AC` |
| `F1642_PHASE_DC.inp` | `4016628` | `51FF2B5002900F1CA7B461CFFA22135E1FB000EBDFA5A7E4832C1B09D33B8B9E` |
| `active_set_boundary_cards.inc` | `507490` | `93CF2F454389F9FB459FD3D59091E84E6488891C05CD1ACDF67900B19F2150D3` |
| `d_lower_bounds.csv` | `3008841` | `8126BA130A8F084E0DA0CBC412159025A64679CFA7FD26E6BAC51497A11E44BC` |
| `driver_f1642_cp02_c6_opt_c_coupled_pdas.py` | `67829` | `0863D80C35AEE25E8187281169B626ACD19C2248676997C7C632C17992DE9AE3` |
| `f42_mixed_uel.for` | `29722` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` |
| `initial_conditions_solution.inc` | `2215721` | `71D0F079DD4CC510EC171D4A2A2941327DB2C7B19709415BB44EB167D0A028E9` |
| `job_notifications.sh` | `11258` | `41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11` |
| `nodal_displacements_initial.csv` | `843560` | `A0AFDAB977F5C1FF88C8DC4199A270E44D1181C0F8E2DCB82BA15A66B89FE4C0` |
| `nodal_phase_field_initial.csv` | `455674` | `91861ABE206952122AEB0E53C472E0FC9F0833D9BEB475CB0E22C83E1210E3CE` |
| `run_datacheck.sh` | `947` | `8949E3698D30A2145EC4204CC5F9F7A1FB808F349B1C69004077FA666624D3E2` |
| `smoke_import.py` | `2350` | `0D191D58C90C29E6F9B67441C99E0201649A39AAAC9DEC5C6299915167B7DCD0` |
| `submit_F1642_C6_CP02_HELD_LOAD_OPT_C.pbs` | `1754` | `54B5EAB4D457A9A3ED11BBE99ACAFA0EE886198EA5FE84D8792DCA034E8554D6` |
| `PACKAGE_MANIFEST.json` | `10616` | `3C9700A81BD41101E4FC83BE2291933086EF38116572CD55362876FF3D598125` |
| `F1642_C6_CP02_HELD_LOAD_OPT_C_AUTHORIZATION.json` | `3995` | `9952369CEC8F8DCCF127FE310E2F7CF612A71D5CE23E8EF734C79C18E8360408` |
