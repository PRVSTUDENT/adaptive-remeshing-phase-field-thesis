# Method C Triangle Gauss-Point History Transfer: Offline Stage A & Stage B Verification Report

**Report ID:** `METHOD-C-TRIANGLE-GP-STAGE-AB-20261206`  
**Reviewed Authorization:** `HND-METHODC-TRI-GP-PROPOSAL-20261206-001` (`APPROVE`, `master_goal_status = OPEN`)  
**Active Research-Contract Scope:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (cross-referenced to overarching `THESIS_TRANSFER_ENERGY_GAP_CLOSURE_V1`, `OPEN`)  
**Primary Reference Baseline:** Highly refined standard FEM/phase-field baseline (`1425932`, `1425934`, `1425936`, and Case 3 normal baseline)  
**Machine-Readable Audit JSON:** [method_c_triangle_gp_stage_ab_audit.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_triangle_gp_stage_ab_audit.json)  
**Verification Script:** [verify_method_c_triangle_gp_stage_ab.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/verify_method_c_triangle_gp_stage_ab.py)  
**Unit Test Suite:** [test_method_c_triangle_gp_stage_ab.py](file:///D:/Master%20thesis/Adaptive%20remeshing/tests/unit/test_method_c_triangle_gp_stage_ab.py)

---

## 1. Execution Scope, Concrete Commands, and Governance Compliance

- **Zero HPC Submissions:** `0` PBS jobs submitted; Stage C remains deferred until independent review approves Stage A–B results.
- **Zero Code Modifications to Solver/Engine/Orchestrators:** Frozen UELs (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` and `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`), `scripts/state_transfer/isoparametric_gp_transfer.py` (`6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`), `scripts/state_transfer/build_package171_r12.py` (`30A6550EC48F4B1945920B851C23D4207ACA5122703E16FD5D8E44187D943CEE`), and all Case 1/2/3/5 orchestrators remain bitwise unchanged.
- **`GAP-TRI-01` Untracked Origin Flag:** `scripts/hpc/benchmark_binned_gp_transfer.py` is `UNTRACKED_LOCAL_ONLY` (absent from committed repository history) and is **not** cited as committed provenance. All defect and regression findings below rely solely on committed repository files (with optional local-only `D:\mc3_local\validation_phase1b` `.inp` IC cross-checks explicitly tagged `local_only_not_committed_to_git`).
- **Inconsistency & Uncertainty Corrections Applied:** [METHOD_C_PROD_PHASE1B_INVENTORY_AND_TRIANGLE_GP_PROPOSAL.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/METHOD_C_PROD_PHASE1B_INVENTORY_AND_TRIANGLE_GP_PROPOSAL.md) and [method_c_prod_phase1b_inventory_and_continuity.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_prod_phase1b_inventory_and_continuity.json) were corrected to (a) distinguish `1425914`/`1425915`/`1425158` purged ODBs (`MISSING`) from `1425070`'s 61 remote-only ODBs (`PRESENT_REMOTE_ONLY`, Step-1 content `NOT INSPECTED`, Cycles 0–59 `uel_energy_balance.csv` overwritten = `MISSING`), (b) name unisolated uncertainty on small nonmatching energy jumps rather than asserting exclusively re-discretization plus interpolation residual, and (c) flag `GAP-TRI-01`.
- **Concrete Commands Executed:**
  - `py -3 -u scripts/validation/verify_method_c_triangle_gp_stage_ab.py` (`Exit 0`, `2m57s`; produced `method_c_triangle_gp_stage_ab_audit.json`, `36,820` bytes)
  - `pytest tests/unit/test_method_c_triangle_gp_stage_ab.py tests/unit/test_method_c_transfer_irreversibility_energy_audit.py tests/unit/test_package171_r12_qualification.py tests/unit/test_isoparametric_gp_transfer.py -v` (`39/39 PASSED` in `39.69s`)

---

## 2. Stage A: Synthetic Unit Tests (`T1–T6`)

Implemented in `verify_method_c_triangle_gp_stage_ab.py` and `test_method_c_triangle_gp_stage_ab.py` using a non-invasive fail-closed wrapper `run_candidate_isoparametric_gp_transfer` around unmodified `transfer_isoparametric_gp_history`:

| Test ID | Verification Target | Candidate Outcome | Legacy `c3_orch.transfer_gp_history` Comparison | Status |
| :--- | :--- | :--- | :--- | :--- |
| **`T1`** | 1-GP donor tri (`12.5` MPa) $\to$ receiver quad | Exact `12.5` MPa (`max_abs_err = 0.0` MPa) | Returns `H1/3 = 4.166667` MPa (`err = 8.333333` MPa) | **PASS** |
| **`T2`** | 4-GP linear donor quad $\to$ off-centroid receiver tri (`16.5` MPa) | Reproduces `16.5` MPa (`err = 3.55e-15` MPa) via `M_k(xi, eta)` | Returns unweighted 4-GP mean `11.5` MPa (`err = 5.00` MPa) | **PASS** |
| **`T3`** | Congruent & shifted 1-GP tri $\to$ tri (`12.5` MPa) | Exact `12.5` MPa (`err = 0.0` MPa on both) | Returns `H1/3 = 4.166667` MPa on shifted tri | **PASS** |
| **`T4`** | Slit/flank separation (`y=70.0`, `x<=10.0`, `coincident_slit_pairs`) | Upper (`20.0` MPa) / lower (`0.5` MPa) isolated (`max_err = 0.0` MPa) | — | **PASS** |
| **`T5`** | Missing donor tri key & out-of-bbox same-flank fallback | Raises `KeyError` fail-closed for both quad & tri receivers (closing raw L621 silent `0.0` nuance); out-of-bbox fallback hits `4` quad + `1` tri GPs (`>0`); far out-of-domain quad raises `ValueError` | Legacy returns `0.0` outside `1e-5` bbox | **PASS** |
| **`T6`** | Convex clamp bounds & frozen UEL hashes | `0.0 <= H <= 10.0` MPa; `CE8D5EDC...` & `D9C47D11...` verified | — | **PASS** |

---

## 3. Stage B: Offline Mixed-Mesh Regression (`JOB3->JOB4` & `phase1b C48->C52`)

### 3.1 Causal Cutoffs, Coverage, and Historical-vs-Reference IC Identity

All runs use `slit_y = 70.0` mm, `slit_a0 = 10.0` mm, `bin_size = 0.4` mm, `uses_future_frames = false`, and frozen Step-2 terminal donor states:

| Transition | Donor $\to$ Receiver Elements (`Quads`/`Tris`, `Tri %`) | `*UEL PROPERTY` (`l0`, `Gc` [kN/mm]) | Candidate GP Coverage (`Fallback` / `Unmatched`) | Historical `.inp` IC Max Diff vs Candidate / Legacy [MPa] |
| :--- | :--- | :--- | :--- | :--- |
| **`JOB3 -> JOB4`** (`1424778 -> 1424780`) | `38,301`/`1,011` $\to$ `59,936`/`1,752` (`2.84%`) | `0.285`, `0.00270` | **`100.0%`** (`0` / `0`) | **Candidate match:** `4.730e-7` (Q), `1.672e-8` (T); vs Legacy: `0.4710` (Q), `0.4110` (T) *(committed `JOB4.inp`)* |
| **`phase1b C48 -> C49`** (`u2=0.2894` mm) | `16,748`/`353` $\to$ `22,358`/`492` (`2.15%`) | `0.285`, `0.00228` | **`100.0%`** (`0` / `0`) | Legacy match: `4.932e-6` (Q), `4.312e-7` (T); vs Cand: `40.7723` (Q), `10.6106` (T) *(local `CYCLE49.inp`)* |
| **`phase1b C49 -> C50`** (`u2=0.3000` mm) | `22,358`/`492` $\to$ `24,246`/`505` (`2.04%`) | `0.285`, `0.00228` | **`100.0%`** (`0` / `0`) | Legacy match: `5.000e-6` (Q), `4.556e-7` (T); vs Cand: `62.1948` (Q), `67.0334` (T) *(local `CYCLE50.inp`)* |
| **`phase1b C50 -> C51`** (`u2=0.3101` mm) | `24,246`/`505` $\to$ `25,316`/`499` (`1.93%`) | `0.285`, `0.00228` | **`100.0%`** (`0` / `0`) | Legacy match: `5.000e-6` (Q), `4.406e-7` (T); vs Cand: `55.2000` (Q), `62.6779` (T) *(local `CYCLE51.inp`)* |
| **`phase1b C51 -> C52`** (`u2=0.3217` mm) | `25,316`/`499` $\to$ `25,826`/`605` (`2.29%`) | `0.285`, `0.00228` | **`100.0%`** (`0` / `0`) | Legacy match: `5.000e-6` (Q), `4.915e-7` (T); vs Cand: `29.5029` (Q), `51.8025` (T) *(local `CYCLE52.inp`)* |

- **Lineage confirmation:** Committed `PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4.inp` matches `isoparametric_gp_transfer` within `%0.7e` rounding across all `241,496` GPs, whereas `phase1b` `C49..C52` matched `c3_orch.transfer_gp_history`.

### 3.2 Per-Family Divergence Breakdown (`Candidate` vs `Legacy c3_orch`)

| Transition | Quad $\leftarrow$ Quad (`Count`, `Max` [MPa]) | Quad $\leftarrow$ Tri `H1/3` (`Count`, `Max` [MPa], `>1e-4` / `>1.0`) | Tri $\leftarrow$ Tri `H1/3` (`Count`, `Max` [MPa], `>1e-4` / `>1.0`) | Tri $\leftarrow$ Quad Mean vs Bilinear (`Count`, `Max` [MPa], `>1e-4` / `>1.0`) |
| :--- | :--- | :--- | :--- | :--- |
| **`JOB3 -> JOB4`** | `237,348`, `9.66e-10` | `2,396`, **`0.4710`** (`173` / `0`) | `25`, **`0.000127`** (`3` / `0`) | `1,727`, **`0.4110`** (`8` / `0`) |
| **`C48 -> C49`** | `88,714`, `2.94e-8` | `718`, **`40.7723`** (`168` / `15`) | `13`, **`0.000201`** (`2` / `0`) | `479`, **`10.6106`** (`24` / `5`) |
| **`C49 -> C50`** | `96,293`, `6.07e-8` | `691`, **`62.1948`** (`294` / `8`) | `27`, **`67.0334`** (`6` / `1`) | `478`, **`40.0670`** (`28` / `11`) |
| **`C50 -> C51`** | `100,761`, `4.52e-8` | `503`, **`55.2000`** (`136` / `13`) | `140`, **`62.6779`** (`81` / `4`) | `359`, **`13.5630`** (`10` / `3`) |
| **`C51 -> C52`** | `102,726`, `3.86e-8` | `578`, **`29.5029`** (`256` / `7`) | `137`, **`51.8025`** (`20` / `4`) | `468`, **`19.7550`** (`26` / `7`) |

### 3.3 Reconstructed Domain Integrals ($\int_\Omega H \, d\Omega$ and Initial $E_{\mathrm{frac}}^{(0)}(d)$)

| Transition | Donor $\int H\,d\Omega$ [kN] | Legacy $\int H\,d\Omega$ (`Delta %` vs Donor) | Candidate $\int H\,d\Omega$ (`Delta %` vs Donor) | Triangle Subdomain $\int_{\Omega_{\text{tri}}} H\,d\Omega$ Cand vs Legacy | Reconstructed Initial $E_{\mathrm{frac}}^{(0)}(d)$ [kN*mm] |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`JOB3 -> JOB4`** | `1.44685` | `1.43722` (`-0.666%`) | `1.44172` (`-0.355%`) | `0.04552` vs `0.04445` kN (`+2.42%`) | `0.012982` |
| **`C48 -> C49`** | `867.910` | `866.540` (`-0.158%`) | `867.798` (`-0.013%`) | `1.60224` vs `1.52976` kN (`+4.74%`) | `0.233853` |
| **`C49 -> C50`** | `950.470` | `946.810` (`-0.385%`) | `947.950` (`-0.265%`) | `3.99660` vs `3.62007` kN (`+10.40%`) | `0.296431` |
| **`C50 -> C51`** | `1039.785` | `1036.720` (`-0.295%`) | `1039.422` (`-0.035%`) | `2.56390` vs `1.46270` kN (`+75.29%`) | `0.330204` |
| **`C51 -> C52`** | `1153.603` | `1154.333` (`+0.063%`) | `1156.021` (`+0.210%`) | `3.62729` vs `2.73058` kN (`+32.84%`) | `0.351576` |

- Global $\int_\Omega H\,d\Omega$ shifts remain below `0.36%` (`JOB3->JOB4`) and `0.27%` (`phase1b`) because triangles occupy only `1.93%–2.84%` of elements, whereas local transition-ring triangle integrals increase `+4.74%` to `+75.29%` and local point maxima jump by up to `67.03` MPa (`C49->C50`).

---

## 4. Package 171 R12 Bitwise Identity & Case 1/2/5 Isolation

- **Package 171 R12 (`C5 -> C6`, pure-quad `12,996 -> 15,252` CPE4, `0` triangles, Job `1419566` `CP03` `EAA122B9...`):**
  - Re-executing `transfer_isoparametric_gp_history` + `format_solution_inc` in memory yields SHA-256 `22B331F3F55521F06D9F5E25AD653FFA13FDE10287D331375E6CF8A390BDA101`, **bitwise identical** to committed `models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/initial_conditions_solution.inc` (`extrapolation_count = 26,412`, `clamped_count = 11,994`, `negative_prevented_count = 7`, `exceptional_mapping_count = 0`). **Package 171 R12 is NOT affected.**
- **Case 1/2/5 Isolation:**
  - `case1_291` (`5EE59E77...`), `case2_292` (`22141D56...`), `case2_cost` (`A060C9DE...`), and `case5_cost` (`C55FC4F6...`) all match their expected SHA-256 hashes bitwise, contain `0` occurrences of `transfer_gp_history` or `isoparametric_gp_transfer`, and use `transfer_state_fields` + `compute_tri_gp_coords`.

---

## 5. Limitations, Uncertainties, and Next Gated Step

1. **Causal Evidence Remains `PLANNED`:** Stages A–B are purely offline (`0` solver executions). Downstream coupled `Step-1-Hold` `RF2`, `E_frac`, `E_el`, `E_tot`, `SDV1` irreversibility, and crack-trajectory sensitivity remain unmeasured until an independently reviewed Stage C solver diagnostic runs.
2. **Stage C Transition Selection (`GAP-TRI-04` / `GAP-TRI-05`):** Notice `C48->C49` is milder on receiver triangles (`10.61` MPa max diff on tri-to-quad-host, `0.0002` MPa on tri-to-tri, `40.77` MPa on quad-to-tri-host) than `C49->C50` (`67.03` MPa on tri-to-tri, `62.19` MPa on quad-to-tri-host, `40.07` MPa on quad-to-tri). Any Stage C single-remesh diagnostic should attribute effects using this per-family breakdown (`Quad <- Tri H1/3` vs `Tri <- Tri H1/3` vs `Tri <- Quad bilinear`).
3. **Unmodified Shared Engine:** Because `isoparametric_gp_transfer.py` (`6B421EB1...`) was not edited in Stage A–B, its L620–623 silent `0.0` fallback for missing keys on `r_tris` remains in the unmodified file and is currently guarded by `run_candidate_isoparametric_gp_transfer` in `verify_method_c_triangle_gp_stage_ab.py` pending independent review of Stage A–B.
