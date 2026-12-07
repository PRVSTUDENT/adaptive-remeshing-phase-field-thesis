# Method C Case 3 Isolated Stage C (`C48 -> C49`) Triangle GP History Transfer Fix Package & Offline Verification Report

**Report ID:** `METHOD-C-CASE3-STAGE-C-C48-C49-TRI-GP-FIX-20261207`  
**Task ID:** `METHOD-C-CASE3-STAGE-C-C48-C49-TRI-GP-FIX-20261207`  
**Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)  
**Authorizing Predecessor Review:** `HND-METHODC-TRI-GP-STAGE-AB-20261206-001` (`APPROVE` for offline Stage A–B and scoped single-remesh Stage C `C48 -> C49` diagnostic; `master_goal_status = OPEN`)  
**User Directive:** Explicitly prioritized fixing outstanding Case 3 incremental adaptive remeshing issues in an isolated package-local test copy rather than only documenting them, without touching shared engines or frozen UELs, without reopening unrelated optimization, and submitting only if HPC is reachable and all reviews/checks genuinely pass.  
**Isolated Package Directory:** [296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/PACKAGE_MANIFEST.json)  
**Deterministic Builder:** [build_case3_stage_c_c48_c49_tri_gp_package.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/build_case3_stage_c_c48_c49_tri_gp_package.py)  
**Audit JSON:** [case3_stage_c_c48_c49_tri_gp_package_audit.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/case3_stage_c_c48_c49_tri_gp_package_audit.json)  
**Unit Test Suite:** [test_case3_stage_c_c48_c49_tri_gp_package.py](file:///D:/Master%20thesis/Adaptive%20remeshing/tests/unit/test_case3_stage_c_c48_c49_tri_gp_package.py)

> **Post-Review Language Correction & R2 Supersession Note (07 December 2026):** The commit-`d3b0ffa8c` version of this report (`SHA-256 8C6CACF4D6E6B50ADD6DA361B9081934341C83B4548A42B68B027F8D105EFDE1`) was reviewed under `HND-METHODC-CASE3-STAGEC-PKG-20261207-001` (archived response `D261CB93...` preserved untouched; user reported PAD pasted that request twice; transaction NOT resent). This revision corrects two unsupported statements in the original text: (1) the Cycle 1 `-11.33%` / `-11.31%` force discontinuity cause is **unproven** (discretization/stiffness relaxation vs. state-transfer error remains a hypothesis requiring controlled experiments, not an established cause), and (2) the `C48 -> C49` deck diff isolates only the **combined** history-transfer operator replacement in `*INITIAL CONDITIONS, TYPE=SOLUTION` (`0` non-IC diffs, `2,656` IC diffs), NOT the three simultaneous sub-mechanisms individually. Deterministic host-selection audit and conflicting-normalized-key defects identified in Package `296` (`r1`, preserved untouched) are fixed in superseding isolated Package `297` (`297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2`); see [METHOD_C_CASE3_STAGE_C_C48_C49_TRI_GP_PACKAGE_R2_REPORT.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_CASE3_STAGE_C_C48_C49_TRI_GP_PACKAGE_R2_REPORT.md). Physical behavior remains **UNVALIDATED** (`0` local or HPC solver runs until execution scope and scientific gates are established; Muse's claim of a Dec 7 user instruction authorizing local Windows PC execution is NOT accepted because the canonical request's local-PC-only passage applies to `HISTORICAL_CAMPAIGN_GOAL_ID: METHOD_C_COMPLEX_MODELS_V1`, dated 25 Nov 2026).

---

## 1. Executive Summary: Fixable vs. Actually Fixed & Tested vs. Unfixed

| Issue Category | Specific Case 3 Issue | Status | Evidence & Exact Boundary |
| :--- | :--- | :---: | :--- |
| **Actually Fixed & Offline-Tested (Isolated Package Copy)** | Legacy `c3_orch.transfer_gp_history` triangle `H_1/3` attenuation (`range(1,4)`), unweighted 4-GP quad-to-tri mean, bbox-clipped / missing fallback, and silent `0.0` on missing donor tri keys (including unmodified `isoparametric_gp_transfer.py` L619–624 nuance) | **FIXED & OFFLINE-TESTED IN ISOLATED PACKAGE `296` (SUPERSEDED BY `297` R2 FOR WRAPPER AUDIT/KEY HARDENING)** | Implemented in package-local [case3_stage_c_orchestrator_patched.py](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/case3_stage_c_orchestrator_patched.py) (`B958587D...`, derived from `9DDE7BB8...`). Verified directly via Stage A T1–T6 (`PASS`), `smoke_import.py` (`PASS`), combined history-transfer operator IC-only `C48 -> C49` deck diff (`160,102` lines, **`0` non-IC diffs**, `2,656` IC diffs — isolating the combined operator replacement, not the three simultaneous sub-mechanisms individually), 9/9 byte-for-byte deterministic rebuild parity, Package 171 R12 bitwise identity (`22B331F3...`), Case 1/2/5 isolation, `mode1_execution_gate.validate_manifest` (`PASS`), and `Invoke-Mode1Execution.ps1 -DryRun` (`Exit 0`). Shared engines, legacy Case 3 orchestrators, and frozen UELs (`CE8D5EDC...`, `D9C47D11...`) remain bitwise untouched. Physical solver outcome remains **UNVALIDATED**. |
| **Fixable / Ready for Gated Solver Execution (Currently Blocked)** | Stage C single-remesh `C48 -> C49` coupled Abaqus re-equilibration & advance solve (`M1_MC_C3_STAGEC_C49`) | **BLOCKED BY LIVE HPC SECURITY MAINTENANCE + UNESTABLISHED EXECUTION SCOPE** | **`0` HPC submissions, `0` local/HPC datachecks, `0` local/HPC solver runs.** Guarded SSH check via `.agents/scripts/Invoke-GuardedSsh.ps1` returned **Exit `1`**: *"Due to an urgent security maintenance login to this node is currently not possible. We'll inform you as soon as access is possible again. Connection closed by 139.20.68.154 port 22"*. Downstream Step-1-Hold `RF2`, `E_frac`, `E_el`, `E_tot`, `SDV1` irreversibility, and crack-trajectory effects remain `causal_evidence_status = PLANNED`. |
| **Fixable (Deferred Pending `C48 -> C49` Solver Review)** | Worst-case `C49 -> C50` divergence check (`67.03` MPa tri-to-tri, `62.19` MPa quad-to-tri, `40.07` MPa tri-to-quad) & production Case 3 orchestrator rollout | **DEFERRED (`GAP-TRI-04`)** | Must not be executed or rolled into shared/production orchestrators without reviewed Stage C `C48 -> C49` solver evidence. |
| **NOT Fixed (Requires Controlled Mesh-Resolution & Transfer Studies)** | Early-cycle Cycle 1 `-11%` Step-1 hold force jump (`-11.33%` in HPC `1425070`: `4.241979 -> 3.761434` kN across `4,671 -> 6,825` elements; `-11.31%` in local Windows run: `4.2420 -> 3.7622` kN) | **UNFIXED — CAUSE UNPROVEN** | **Cause unproven:** coarse-to-refined discretization/stiffness relaxation vs. state-transfer error remains a **hypothesis**, not an established cause (prior `phase1d` same-mesh per-GP `-0.00036%` vs. coarse-to-fine `-27.68%` observations are suggestive only and do not prove stiffness locking is the sole or primary driver). Requires controlled initial-mesh resolution and identical-mesh transfer experiments. |
| **NOT Fixed (Requires Controlled Solver Investigation)** | Cycle 22 fixed-load rupture in `1425070` (`-92.03%` Step-1 hold drop: `0.457378 -> 0.036443` kN at `u2 = 0.271793` mm on identical `26,611 -> 26,611` elements) and post-severance Cycles 23–60 residual force noise (`0.001665..0.002036` kN, `+13.15%..+20.12%`) | **UNFIXED — NOT SOLVED BY OFFLINE TESTS** | Fixed-load instability / structural severance event during Step-1 re-equilibration; offline history-transfer verification does not establish a physical or solver solution. |
| **NOT Fixed / Preserved Limitations** | Unilateral nodal lower bound `d >= d_old` absent across remeshing/unloading (`phase1b` wake `d` drops to `-0.1065`); unresolved 6x Case 3 peak-force discrepancy (`4.3318` kN vs `~0.7` kN literature); missing historical artifacts | **PRESERVED TRUTHFULLY** | All historical results and `MISSING` / `PRESENT_REMOTE_ONLY` statuses preserved unaltered (Section 6). |

---

## 2. Exact Live HPC Maintenance Blocker (Verified via Guarded SSH)

Live HPC connectivity was probed strictly through `.agents/scripts/Invoke-GuardedSsh.ps1`:

```text
Command: powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "hostname; date; qstat -u pr21vyci 2>&1 || true"
Exit Code: 1
Output:
Due to an urgent security maintenance login to this node is currently not possible. We'll inform you as soon as access is possible again.
Connection closed by 139.20.68.154 port 22
```

Because login access to `139.20.68.154` is closed for urgent security maintenance:
1. Remote staging to `/scratch9/pr21vyci/runs/mode1_296_case3_stage_c_c48_c49_tri_gp_fix_r1`, Abaqus 2023 datacheck execution (`run_datacheck.sh`), and live technical preflight inside `scripts/hpc/Invoke-Mode1Execution.ps1` cannot execute.
2. **Zero** PBS jobs were submitted (`hpc_submissions = 0`), **zero** accounting entries were created in `MODE1_EXECUTION_LEDGER.json` / `MODE1_BATCH_SUBMISSIONS.json`, and **zero** per-job permits or artificial credentials were created.

---

## 3. Isolated Package-Local Fix Architecture & Provenance

All new executable artifacts are isolated inside [models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/PACKAGE_MANIFEST.json) (`9` files, deterministic UTF-8 LF, zero `__pycache__`, zero edits to shared engines, legacy Case 3 orchestrators, frozen UELs, or packages `171`/`290..295`):

| Package File | Size [B] | SHA-256 | Role & Provenance |
| :--- | ---: | :--- | :--- |
| `case3_stage_c_orchestrator_patched.py` | `97,979` | `B958587D0FAF17198A8F57427DAB04B751209BE75E00E226B310895416EFA801` | Isolated test copy derived from committed `290_method_c_case3/case3_single_job_orchestrator.py` (`9DDE7BB8...`); patches ONLY `transfer_gp_history()` (delegating to unmodified `scripts/state_transfer/isoparametric_gp_transfer.py` `6B421EB1...` with fail-closed donor completeness pre-check & symmetric `cd <= 0.05` receiver-tri guard) + deterministic LF write in `assemble_coupled_deck()`. |
| `PK_METHOD_C_CASE3_STAGE_C_C49_PATCHED.inp` | `9,920,469` | `4C3B098A9BE3A63423040E2BCE50BCEE22CDBE38F53295623D026A04143822C5` | 3-layer coupled C49 deck (`22,850` physical elements: `22,358` quads + `492` tris; `68,550` layered elements; `22,863` physical nodes + RP `999999`; `l0=0.2850`, `Gc=0.002280`, `u2: 0.2894 -> 0.2994` mm). |
| `f42_mixed_uel.for` | `29,722` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | Bitwise copy of frozen committed UEL (`models/computational_cost_analysis/case3/method_c/f42_mixed_uel.for`). |
| `job_notifications.sh` | `11,258` | `41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11` | Bitwise copy of `scripts/hpc/notifications/job_notifications.sh`. |
| `run_datacheck.sh` | `917` | `E538339351134F862A25D4CDDEA2C538F407E92EFB54F8109D7D135250CE8F1F` | Abaqus 2023 `datacheck` script (`M1_MC_C3_STAGEC_C49_DC`, 1 CPU, 8 GB, `AUTHENTIC_DATACHECK_PASS`, zero `***ERROR`). |
| `submit_M1_MC_C3_STAGEC_C49.pbs` | `1,464` | `09C2FD66803BDE86E3AC63DDE37246B9D12DA0FAB297A7497BD0358D5C324819` | 1-CPU serial (`16` GB, `4` h, `entry_imfdfkmq`), `#PBS -m abe`, `#PBS -M pr21vyci@mailserver.tu-freiberg.de`, start/terminal traps, preserves `PK_METHOD_C_CASE3_STAGE_C_C49_PATCHED_uel_energy_balance.csv`. |
| `smoke_import.py` | `1,956` | `7D5B64045FB3A065A0AEF2EBD010847103ADED22B623C604415C75C09F15A848` | Offline smoke verifier (`STAGE_C_C48_C49_SMOKE_IMPORT_PASS`). |
| `PACKAGE_MANIFEST.json` | `8,839` | `598A34A21F7C59654F283F260D2CACD2656D15EFFB422BD75373DD8885405FE0` | Deterministic sorted-key package manifest and audit summary. |
| `M1_MC_C3_STAGEC_C49_AUTHORIZATION.json` | `3,362` | `CA7294A9642D76AF9A396DCEF300DF8006B4C06A8381CEF8286B698077F985C4` | `mode1-qualified-batch-v2` manifest (`max_submissions=1`, `automatic_retry=false`, `OFFLINE_CANDIDATE_NOT_SUBMITTED_HPC_MAINTENANCE_BLOCKED`). |

**Causal Donor Cutoff (`uses_future_frames = false`):**
- Donor C48 physical mesh: `models/pandey_kumar_mode1/290_method_c_case3/phase1d_hold_force_investigation/PK_METHOD_C_CASE3_CYCLE48_PHYS.inp` (`3B56CC50...`, `16,748` quads + `353` tris = `17,101` elements).
- Donor C48 terminal state: `models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE48_state.json` (`D8F51CA3...`, `u2 = 0.2894` mm, `RF2 = 2.311824` kN).
- Receiver C49 physical mesh: `models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE49_PHYS.inp` (`ECA0A9E0...`, `22,358` quads + `492` tris = `22,850` elements, `2.153%` tris).
- Spatial bin-size invariance: independently verified **`0.0` max difference** between `bin_size = 0.4` mm and `bin_size = 2.5` mm across all nodal `d` and all `89,924` GPs (both patched and legacy operators).

---

## 4. Candidate Characterization, Per-Family Attribution & Regression Scope

### 4.1 Combined History-Transfer Operator IC-Only Deck Isolation (`PK_METHOD_C_CASE3_STAGE_C_C49_PATCHED.inp` vs Legacy-Assembled Deck)
- **Experimental isolation scope:** This comparison isolates the **combined history-transfer operator replacement** inside `*INITIAL CONDITIONS, TYPE=SOLUTION` (`0` non-IC differences). It does **not** individually isolate the three simultaneous operator changes (donor-triangle `H_1/3` attenuation removal, quad-to-triangle bilinear `M_k + convex_clamp` vs. 4-GP mean reconstruction, and fail-closed/fallback handling), which are attributed separately by transfer family in Section 4.2.
- Total lines: **`160,102`**
- Non-`*INITIAL CONDITIONS, TYPE=SOLUTION` line differences: **`0`** (nodes, elements, sets, UEL properties, material, kinematic equations, amplitudes, Step-1-Hold `u2=0.2894`, Step-2-Advance RIKS `u2=0.2994`, and output requests are **100% bitwise identical**).
- `*INITIAL CONDITIONS, TYPE=SOLUTION` line differences: **`2,656`**.
- Deck `%14.7e` IC round-trip check vs in-memory patched `H`: max `4.932e-6` MPa (quads), `4.155e-7` MPa (tris).
- Optional local historical `D:\mc3_local\validation_phase1b\PK_METHOD_C_CASE3_CYCLE49.inp` (`EF1B9B6A...`, explicitly tagged `local_only_not_committed_to_git`): matches legacy-assembled `H` to `4.932e-6` MPa (quads) / `4.312e-7` MPa (tris) and diverges from patched `H` by `40.7723` MPa (quads) / `10.6106` MPa (tris).

### 4.2 Per-Family Divergence Attribution (`C48 -> C49`, `GAP-TRI-05`)
Because the candidate replacement changes three mechanisms simultaneously (`H_1/3` fix on donor tris, bilinear `M_k + convex_clamp` on `Tri <- Quad`, and fail-closed unbounded fallback), every changed GP on `C48 -> C49` is explicitly attributed by family:

| Transfer Family | GP Count | Max `|Delta H|` [MPa] | MAE [MPa] | RMS [MPa] | `>1e-4` / `>1.0` MPa | Mechanism Attributed |
| :--- | ---: | ---: | ---: | ---: | :---: | :--- |
| **`Quad <- Tri` (`H_1/3` fix)** | `718` | **`40.7723`** | `0.3485` | `2.8857` | `168` / `15` | Restores `3x` `H_1` (max `20.386 -> 61.159` MPa); **dominant magnitude family** |
| **`Tri <- Quad` (bilinear vs mean)** | `479` | **`10.6106`** | `0.0424` | `0.5252` | `24` / `5` | Replaces unweighted 4-GP mean with bilinear `M_k(xi, eta)` + `convex_clamp` |
| **`Tri <- Tri` (`H_1/3` fix)** | `13` | **`0.000201`** | `7.35e-5` | `9.13e-5` | `2` / `0` | Restores `3x` `H_1` (`0.000101 -> 0.000302` MPa); minor on `C48->C49` |
| **`Quad <- Quad` (parity)** | `88,714` | `2.94e-8` | `2.34e-11` | `4.56e-10` | `0` / `0` | Shared-edge tie-break only (zero meaningful change) |
| **Unbounded fallback** | `0` | `0.0` | `0.0` | `0.0` | `0` / `0` | `100.0%` containment (`0` quad / `0` tri fallbacks on `C48->C49`; exercised in synthetic `T5`) |
| **All GPs combined** | **`89,924`** | **`40.7723`** | `0.00301` | `0.2607` | `194` / `20` | Exact sum `718 + 479 + 13 + 88,714 = 89,924` |

**Reconstructed Domain Integrals ($\int_\Omega H\,d\Omega$):**
- Donor `C48`: `867.9104` kN (`866.0378` quads + `1.8726` tris).
- Legacy `c3_orch`: `866.5402` kN (`-0.1579%` vs donor; `1.5298` kN on tris).
- Patched `296`: `867.7978` kN (**`-0.0130%` vs donor**; `1.6022` kN on tris, **`+4.738%`** vs legacy on triangle subdomain).
- Reconstructed initial $E_{\mathrm{frac}}^{(0)}(d)$: `0.233853` kN·mm (identical between legacy and patched because nodal `d` transfer is unchanged).

**Existing Reviewed Legacy `C48 -> C49` Solver Baseline (Comparison Anchor Once Stage C Executes):**
- Donor `C48` `RF2 = 2.311824` kN (`u2 = 0.2894` mm) $\to$ Legacy `C49` Step-1-Hold `RF2 = 2.297643` kN (`-0.613%` vs donor, `-0.6098%` in summary), `E_frac: 0.26196 -> 0.26368` kN·mm (`+0.656%`), `E_el: 0.33452 -> 0.33247` kN·mm (`-0.613%`), `E_tot: -0.056%`, Step-2 terminal `u2 = 0.29998805` mm, `RF2 = 1.619497` kN, `Delta E_frac = +0.05740` kN·mm.

### 4.3 Regression Scope Verification
- **Package 171 R12 (`C5 -> C6`, `12,996 -> 15,252` CPE4 quads, `0` triangles, CP03 `EAA122B9...`):** Rebuilt `initial_conditions_solution.inc` matches committed `22B331F3F55521F06D9F5E25AD653FFA13FDE10287D331375E6CF8A390BDA101` **bitwise** (`extrapolation_count = 26,412`, `clamped_count = 11,994`, `negative_prevented_count = 7`, `exceptional_mapping_count = 0`).
- **Case 1/2/5 Isolation:** `case1_291` (`5EE59E77...`), `case2_292` (`22141D56...`), `case2_cost` (`A060C9DE...`), and `case5_cost` (`C55FC4F6...`) remain bitwise unchanged with `0` references to `transfer_gp_history` or `isoparametric_gp_transfer`.
- **Frozen UELs & Shared Engines:** `f42_mixed_uel.for` (`CE8D5EDC...` and `D9C47D11...`), `isoparametric_gp_transfer.py` (`6B421EB1...`), `290_method_c_case3/case3_single_job_orchestrator.py` (`9DDE7BB8...`), and `scripts/remeshing/case3_single_job_orchestrator.py` (`9DDE7BB8...`) remain bitwise unchanged.

---

## 5. Offline Tests & Verification Commands Executed

1. `py -3 -u scripts/validation/build_case3_stage_c_c48_c49_tri_gp_package.py` — **Exit `0`** (`41s`), generated 9 package files + `case3_stage_c_c48_c49_tri_gp_package_audit.json`.
2. `py -3 -B models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/smoke_import.py` — **Exit `0`** (`STAGE_C_C48_C49_SMOKE_IMPORT_PASS`).
3. `py -3 -m pytest tests/unit/test_case3_stage_c_c48_c49_tri_gp_package.py tests/unit/test_method_c_triangle_gp_stage_ab.py tests/unit/test_method_c_transfer_irreversibility_energy_audit.py -v` — **`20 passed in 60.05s`** (local working tree; includes direct Stage A T1–T6 on `case3_stage_c_orchestrator_patched.py` and 9/9 byte-for-byte deterministic rebuild parity).
4. **Clean detached git worktree (`HEAD` `12e15f391` + new governed files only, zero untracked local fixtures):** `pytest tests/unit/test_case3_stage_c_c48_c49_tri_gp_package.py tests/unit/test_method_c_triangle_gp_stage_ab.py tests/unit/test_method_c_transfer_irreversibility_energy_audit.py -v` — **`20 passed in 58.20s`** (`0` errors, temporary worktree removed cleanly).
5. `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/hpc/Invoke-Mode1Execution.ps1 -ManifestPath models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/M1_MC_C3_STAGEC_C49_AUTHORIZATION.json -DryRun` — **Exit `0`** (`DRY_RUN: technical preflight then once-only execution of ready jobs; no human authorization, issuer, grant pin or permit activation`).
6. Bridge & policy tests: `test_bridge_research_contract.ps1` (**`ALL 49 CHECKS PASS`**), `test_agy_policy.ps1` (**`PASS`**), `test_bridge_thesis_review.ps1` (**`ALL THESIS BRIDGE TESTS PASS`**).
7. Live HPC connectivity check: `.agents/scripts/Invoke-GuardedSsh.ps1 -RemoteCommand "hostname; date; qstat -u pr21vyci 2>&1 || true"` — **Exit `1`** (`urgent security maintenance`, `Connection closed by 139.20.68.154 port 22`).

---

## 6. Preserved Limitations, Unfixed Issues & Missing Artifacts

1. **No Physical Claim from Offline Tests:** Passing unit, deck-isolation, and rebuild tests proves only deterministic operator correctness and manifest/controller readiness; actual Step-1-Hold `RF2`, `E_frac`, `E_el`, `E_tot`, `SDV1` irreversibility, and crack-path behavior on `C48 -> C49` remain unmeasured until Abaqus runs after cluster maintenance clears.
2. **Early-Cycle `-11%` Hold Jump (`Cycle 1`):** `-11.33%` (`1425070`) / `-11.31%` (local) remains **unfixed** and requires controlled mesh-convergence and solver experiments.
3. **Cycle 22 Fixed-Load Rupture (`1425070`):** `-92.03%` (`0.457378 -> 0.036443` kN at `u2 = 0.271793` mm, `26,611 -> 26,611` elements) and post-severance Cycles 23–60 residual force noise remain **unfixed** and require controlled solver investigation.
4. **Preserved Missing Artifacts & Pre-Existing Untracked Gaps:**
   - `1425914`, `1425915`, `1425158`: purged `.odb`s (`MISSING`), Cycles 0–3 overwritten `uel_energy_balance.csv` (`MISSING`).
   - `1425070`: Cycles 0–59 overwritten `uel_energy_balance.csv` (`MISSING`); 61 `.odb`s `PRESENT_REMOTE_ONLY` / Step-1 `NOT INSPECTED` (currently unreachable during security maintenance).
   - `phase1b`: Cycles 49–52 overwritten `uel_energy_balance.csv` (`MISSING`); `C53` local-only outside repo.
   - `GAP-TRI-01`, `GAP-TRI-08`, `GAP-TRI-09`, `GAP-TRI-10`, `GAP-TRI-11`: pre-existing local-only fixtures preserved transparently; package `296` itself has **zero** local-only dependencies.
5. **Next Bounded Action Once HPC Maintenance Ends & Package `296` Review Approves:**
   - Verify guarded SSH access restored (`qstat -u pr21vyci`), stage `296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1` to `/scratch9/pr21vyci/runs/mode1_296_case3_stage_c_c48_c49_tri_gp_fix_r1`, execute `run_datacheck.sh` (`AUTHENTIC_DATACHECK_PASS`), and submit at most `1` bounded serial PBS job (`M1_MC_C3_STAGEC_C49`) strictly through `scripts/hpc/Invoke-Mode1Execution.ps1` with once-only accounting.
