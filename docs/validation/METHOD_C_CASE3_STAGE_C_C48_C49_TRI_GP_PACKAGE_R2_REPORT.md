# Method C Case 3 Isolated Stage C (`C48 -> C49`) Triangle GP History Transfer Fix Package R2 — Offline Host-Selection Parity, Conflicting-Key Remediation & Review Scrutiny Report

**Report ID:** `METHOD-C-CASE3-STAGE-C-C48-C49-TRI-GP-R2-AUDIT-FIX-20261207`  
**Task ID:** `METHOD-C-CASE3-STAGE-C-C48-C49-TRI-GP-R2-AUDIT-FIX-20261207`  
**Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)  
**Archived Predecessor Review (Preserved Untouched):** `HND-METHODC-CASE3-STAGEC-PKG-20261207-001` ([validated-response.json](file:///D:/Master%20thesis/Adaptive%20remeshing/project_coordination/bridge_thesis_review/HND-METHODC-CASE3-STAGEC-PKG-20261207-001.validated-response.json), `SHA-256 D261CB93DBD2AEA21B90BE73522217F1D5C108F6AAAF22386EAD7115645D7EC4`)  
**Isolated R2 Package Directory:** [297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/PACKAGE_MANIFEST.json) (supersedes preserved R1 Package `296`)  
**Deterministic R2 Builder:** [build_case3_stage_c_c48_c49_tri_gp_package_r2.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/build_case3_stage_c_c48_c49_tri_gp_package_r2.py)  
**R2 Audit JSON:** [case3_stage_c_c48_c49_tri_gp_package_r2_audit.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/case3_stage_c_c48_c49_tri_gp_package_r2_audit.json)  
**Focused R2 Unit Tests:** [test_case3_stage_c_c48_c49_tri_gp_package_r2.py](file:///D:/Master%20thesis/Adaptive%20remeshing/tests/unit/test_case3_stage_c_c48_c49_tri_gp_package_r2.py)  
**Physical Validation Status:** **`UNVALIDATED_OFFLINE_ONLY`** (`0` local Windows Abaqus runs, `0` local datachecks, `0` HPC PBS submissions, `0` HPC SSH connections; `causal_evidence_status = PLANNED`)

---

## 1. Independent Scrutiny of Archived Review `HND-METHODC-CASE3-STAGEC-PKG-20261207-001` & Transport Record

1. **User-Reported Duplicate PAD Paste Preserved Without Resend:**
   - The user reported that Power Automate Desktop (PAD) pasted the `HND-METHODC-CASE3-STAGEC-PKG-20261207-001` request twice.
   - We explicitly record this user observation and **do not** assert that no duplicate paste occurred.
   - The matching archived response ([HND-METHODC-CASE3-STAGEC-PKG-20261207-001.validated-response.json](file:///D:/Master%20thesis/Adaptive%20remeshing/project_coordination/bridge_thesis_review/HND-METHODC-CASE3-STAGEC-PKG-20261207-001.validated-response.json), `D261CB93...`) and transaction record are preserved untouched; that transaction was **not** resent.
2. **Rejection of Claimed Dec 7 Local-Windows Execution Directive:**
   - The archived review (`D261CB93...`) asserted an `execution_platform_override` sourced to *"Explicit user instruction dated December 7, 2026"* authorizing immediate local Windows PC Abaqus execution for Package `296` (and even listed `1424916.mmaster02` under `protected_jobs`).
   - Direct inspection of the canonical request text ([HND-METHODC-CASE3-STAGEC-PKG-20261207-001.request.txt](file:///D:/Master%20thesis/Adaptive%20remeshing/project_coordination/bridge_thesis_review/HND-METHODC-CASE3-STAGEC-PKG-20261207-001.request.txt#L108-L125)) confirms that the `Local PC only, 0 PBS, cumulative 73 preserved; do not touch job 1424916` passage explicitly belongs to the **25 November 2026** block labeled `HISTORICAL_CAMPAIGN_GOAL_ID: METHOD_C_COMPLEX_MODELS_V1`, which the 6 December routing clarification (L86–89) explicitly classifies as historical campaign context rather than an instruction governing `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1`.
   - Accordingly, neither that historical `METHOD_C_COMPLEX_MODELS_V1` scope nor Muse's assertion is treated as a current user instruction authorizing local Windows solver runs for Case 3. **Zero local or HPC solver runs or datachecks were executed**, and none will be executed until applicable execution scope and scientific gates are explicitly established.

---

## 2. Empirical Assessment of Deterministic Wrapper Defects in Package `296` (`R1`) & Remediation in Isolated Package `297` (`R2`)

All edits are strictly confined to the new isolated package `models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/`. Shared engines (`scripts/state_transfer/isoparametric_gp_transfer.py` `6B421EB1...`, `scripts/state_transfer/build_package171_r12.py`), frozen UELs (`CE8D5EDC...`, `D9C47D11...`), legacy Case 3 orchestrators (`9DDE7BB8...`), Case 1/2/5 orchestrators, and preserved R1 Package `296` (`598A34A2...`, `B958587D...`, `4C3B098A...`) remain **bitwise untouched**.

### 2.1 Defect Class 1 — Actual vs. Audited Receiver Host Selection
- **Confirmed deterministic defects in R1 Package `296` (`case3_stage_c_orchestrator_patched.py` `B958587D...`):**
  1. **Early `break` bypassing shared-engine centroid tie-breaking:** `_locate_host_local` (L724–725) exited on the first contained donor with `cd < 1e-10` (`if req_contained and cd < 1e-10: break`), whereas unmodified `isoparametric_gp_transfer.py` (`6B421EB1...`, L432–441 / L583–590) scans all contained candidates (`c_dist <= containment_tol`) and resolves ties (`abs(c_dist - best_c_dist) <= 1e-12`) by smaller squared centroid distance `center_dist`.
  2. **Mismatched geometric primitives:** R1 called local `inverse_isoparametric_quad` (`tol=1e-10`, `det < 1e-14`, no axis-aligned rectangle fast-path) and local `point_in_triangle` (`detT < 1e-14`), rather than the shared engine's `inverse_isoparametric_quad` (`tol=1e-12`, `det < 1e-15`, rectangle fast-path) and `point_in_triangle` (`det < 1e-15`).
  3. **Mismatched fallback selection:** R1's fallback scan applied `1e-12` + `c2` tie-breaking inside each fallback list, whereas `isoparametric_gp_transfer.py` (L446–464 / L593–611) uses a flat strict `c_dist < best_c_dist` scan.
  4. **Omitted quad same-mesh shortcut:** R1's audit loop did not mirror the `bypass_same_mesh_shortcut=False` shortcut (L365–379 of `isoparametric_gp_transfer.py`).
- **Focused synthetic reproduction (`T7` & `test_02`):**
  - On a shared edge `x = 2.0` between large donor quad `1` (`[0,2]x[0,2]`, `H = 10.0`, visited first) and smaller donor triangle `2` (`(2,0)-(2.2,0.5)-(2,1)`, `H = 99.0`, closer centroid, visited second):
    - Unmodified `isoparametric_gp_transfer.py` actually selected donor triangle `2` (`H = 99.0`) for both a receiver triangle centroid at `(2.0, 0.5)` and a receiver quad GP2 at `(2.0, 0.5)`.
    - R1 Package `296` **falsely audited host type `4` (quad)** for both!
    - R2 Package `297` imports the exact shared-engine primitives, removes the early `break`, matches the flat strict-`<` fallback and same-mesh shortcut, and records **exact `host_eid = 2`, `host_type = 3`** for both (`PASS`), as well as matching the flat strict-`<` fallback host (`host_eid = 1`, `H = 11.0`) when two out-of-domain donor quads differ by `4e-13 < 1e-12` in containment distance (`PASS`).
- **Direct empirical check across all `89,924` `C48 -> C49` GPs:**
  - Probing unmodified `isoparametric_gp_transfer.py` with `H(donor_eid, g) = float(donor_eid)` established the actual donor host element ID at every receiver GP on `C48 -> C49`:
    - Multi-contained GPs on `C48 -> C49`: `1` quad GP, `0` tri GPs.
    - Actual-vs-audited mismatches on `C48 -> C49`: **`0` quad host-EID mismatches, `0` quad host-type mismatches, `0` tri host-EID mismatches, `0` tri host-type mismatches** (`89,924 / 89,924` exact match for both R1 and R2 on this specific `C48 -> C49` mesh).

### 2.2 Defect Class 2 — Conflicting Normalized Donor GP Keys
- **Confirmed deterministic defects in R1 Package `296` (`_normalize_and_validate_donor_history_fail_closed`):**
  - R1 silently overwrote `donor_h_norm[nk] = val` when conflicting aliases normalized to the same `(eid, gp)` key: `{(1, 1): 10.0, "1_1": 25.0}` silently returned `25.0`, and `{"1,1": 10.0, "1_1": 25.0}` silently returned `25.0`.
  - R1 silently accepted conflicting donor-triangle aliases `{(1, 1): 10.0, (1, 0): 25.0}` (shared engine used `10.0` and dropped `25.0`).
  - R1 did not reject malformed key arity (e.g., `(1, 1, 99)`, `"1_1_2"`), mixed delimiters (`"1_1,2"`), or boolean key/value components.
- **R2 Package `297` remediation (`T8` & `test_03`):**
  - Strictly rejects conflicting duplicate normalized keys (`tuple` vs `"_"`, `","` vs `"_"`, whitespace aliases, string-tuple aliases) and conflicting donor-triangle `(eid, 1)` vs `(eid, 0)` aliases with `ValueError`.
  - Strictly rejects malformed arity, mixed delimiters, and boolean key components with `KeyError` (and boolean values with `ValueError`).
  - Deterministically accepts exact-equal idempotent aliases (`{(1, 1): 12.5, "1_1": 12.5, "1,1": 12.5} -> 12.5`).
- **Direct check on authentic `C48` donor JSON (`D8F51CA3...`):**
  - `raw_key_count = 67,345`, `normalized_key_count = 67,345`, `duplicate_identical_count = 0`, `duplicate_conflicting_count = 0`, `tri_both_gp0_and_gp1_count = 0`.
  - Consequently, `PK_METHOD_C_CASE3_STAGE_C_C49_R2_PATCHED.inp` is **100% bitwise identical** (`4C3B098A9BE3A63423040E2BCE50BCEE22CDBE38F53295623D026A04143822C5`) to R1's `PK_METHOD_C_CASE3_STAGE_C_C49_PATCHED.inp`.

---

## 3. Isolated Package `297` (`R2`) Inventory & Combined-Operator Isolation Discipline

All `9` deterministic UTF-8 LF files under [models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/PACKAGE_MANIFEST.json) (zero `__pycache__`):

| Package File | Size [B] | SHA-256 | Role |
| :--- | ---: | :--- | :--- |
| `case3_stage_c_orchestrator_patched_r2.py` | `104,030` | `A92B4AA85FE6E491774586FBF6C2854B91DDC8C1F67FF20AF5481484B0ED5FA5` | Isolated R2 test copy (`derived_from` `9DDE7BB8...`, `supersedes` `B958587D...`) fixing Defects 1 & 2 while wrapping unmodified `isoparametric_gp_transfer.py` (`6B421EB1...`). |
| `PK_METHOD_C_CASE3_STAGE_C_C49_R2_PATCHED.inp` | `9,920,469` | `4C3B098A9BE3A63423040E2BCE50BCEE22CDBE38F53295623D026A04143822C5` | 3-layer coupled C49 deck (`22,850` phys elements: `22,358` quads + `492` tris; bitwise identical to R1 `.inp`). |
| `f42_mixed_uel.for` | `29,722` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | Bitwise copy of frozen committed UEL (`0` edits). |
| `job_notifications.sh` | `11,258` | `41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11` | Bitwise copy of dual-channel notification helper. |
| `run_datacheck.sh` | `926` | `0D0F8C87B6E3348FD5BFFE495B498BABE4B549D22BA8A8B12B974D0C5F48C5D6` | Offline-staged Abaqus datacheck script (`0` executed). |
| `submit_M1_MC_C3_STAGEC_C49_R2.pbs` | `1,482` | `2034F06940A2F0B3494623B95ED2709D69F45B7358C5218E067E76D8FABB3000` | Offline-staged 1-CPU serial PBS script (`0` submitted). |
| `smoke_import.py` | `2,668` | `7DB5F2962F23AE6E509BA712A50690D8245A86CFCF2F5D5337E6ABF849C81B14` | Offline smoke verifier including T1, T7 interface parity, and T8 conflicting-key checks (`STAGE_C_C48_C49_R2_SMOKE_IMPORT_PASS`). |
| `PACKAGE_MANIFEST.json` | `11,271` | `825C760555DA0595D852029C0677CB00477E5B431AE8669521A4029567782173` | Deterministic sorted-key R2 manifest. |
| `M1_MC_C3_STAGEC_C49_R2_AUTHORIZATION.json` | `3,626` | `A25C2EE9DDEEF3942FCFF3F4B614C829FDDC83971488A21B3F874A578F62DC6C` | `mode1-qualified-batch-v2` manifest (`OFFLINE_CANDIDATE_NOT_SUBMITTED_EXECUTION_SCOPE_UNESTABLISHED`, `DryRun Exit 0`). |

**Explicit Scope & Report-Language Corrections Applied (including to [METHOD_C_CASE3_STAGE_C_C48_C49_TRI_GP_PACKAGE_REPORT.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_CASE3_STAGE_C_C48_C49_TRI_GP_PACKAGE_REPORT.md)):**
1. **Combined-operator isolation (not individual sub-mechanism isolation):** Comparing `PK_METHOD_C_CASE3_STAGE_C_C49_R2_PATCHED.inp` against the legacy-assembled C49 deck yields `160,102` total lines, `0` non-IC line differences, and `2,656` `*INITIAL CONDITIONS, TYPE=SOLUTION` line differences. This isolates the **combined history-transfer operator replacement** inside the IC block only; it does **not** isolate the three simultaneous sub-mechanisms (`donor-tri H_1/3` removal, `Tri <- Quad` bilinear `M_k + convex_clamp` vs. 4-GP mean, and fail-closed/fallback guarding) individually. Per-family counts remain `718` `Quad <- Tri` (max `40.7723` MPa), `479` `Tri <- Quad` (max `10.6106` MPa), `13` `Tri <- Tri` (max `0.000201` MPa), `88,714` `Quad <- Quad` (max `2.94e-8` MPa), `0` fallbacks; reconstructed $\int H\,d\Omega$ delta `-0.1579% -> -0.0130%` is an offline interpolation metric, NOT physical fracture energy or coupled energy conservation.
2. **Unproven cause of Cycle 1 force discontinuity:** Early-cycle Cycle 1 `-11.33%` (`1425070`) / `-11.31%` (local) hold force drop is explicitly classified as **`UNPROVEN_HYPOTHESIS_ONLY`**: coarse-to-refined discretization/stiffness relaxation vs. state-transfer error must be separated by controlled initial-mesh resolution and identical-mesh transfer experiments rather than asserted as established.
3. **Preserved historical failures & unvalidated status:** Cycle 22 fixed-load rupture (`-92.03%` on `26,611 -> 26,611` elements in `1425070`), post-severance residual noise, absent unilateral nodal `d >= d_old` lower bound (`-0.1065` wake excursion), 6x peak-force discrepancy, and all `MISSING` / `PRESENT_REMOTE_ONLY` historical artifacts remain preserved untouched. Physical coupled behavior of Package `297` remains **`UNVALIDATED_OFFLINE_ONLY`**.

---

## 4. Offline Verification Executed

1. `py -3 -B -u scripts/validation/build_case3_stage_c_c48_c49_tri_gp_package_r2.py` — **Exit `0`** (`42s`), built 9 deterministic UTF-8 LF files + `case3_stage_c_c48_c49_tri_gp_package_r2_audit.json`, confirming `R2_VS_R1_DECK_BITWISE_IDENTICAL=True` and `89,924/89,924` exact actual-vs-audited host parity on `C48 -> C49`.
2. `py -3 -B -m pytest tests/unit/test_case3_stage_c_c48_c49_tri_gp_package_r2.py tests/unit/test_case3_stage_c_c48_c49_tri_gp_package.py tests/unit/test_method_c_triangle_gp_stage_ab.py tests/unit/test_method_c_transfer_irreversibility_energy_audit.py -v` — **`28 passed in 90.33s`** (`8/8` R2 incl. interface/fallback/shortcut host parity, conflicting normalized key & tri `(eid,0)/(eid,1)` rejection, T1–T8, 9/9 rebuild byte parity, Package 171 R12 bitwise `22B331F3...`, Case 1/2/5 isolation, governance scrutiny + `7/7` preserved R1 Package `296` + `5/5` Stage A–B + `8/8` v2 audit).
3. `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/hpc/Invoke-Mode1Execution.ps1 -ManifestPath models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/M1_MC_C3_STAGEC_C49_R2_AUTHORIZATION.json -DryRun` — **Exit `0`**.
4. `test_bridge_research_contract.ps1` (**`ALL 49 CHECKS PASS`**), `test_agy_policy.ps1` (**`PASS`**), `test_bridge_thesis_review.ps1` (**`ALL THESIS BRIDGE TESTS PASS`**).
5. **Execution counts:** `0` local Windows Abaqus runs, `0` local datachecks, `0` HPC PBS submissions, `0` HPC SSH connections; `master_goal_status = OPEN`.
