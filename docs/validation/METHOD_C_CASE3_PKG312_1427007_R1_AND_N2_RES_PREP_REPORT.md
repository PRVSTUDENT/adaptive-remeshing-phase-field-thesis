# Method C Case 3 Package 312 — `1427007` R1 Audit Fix (`G01–G03`) & Cycle 2 Offline Preparation (`N2_RES`, `G04–G05`)

**Task ID:** `METHOD-C-CASE3-N1-RES-G01-G05-AND-N2-RES-PREP-20261209`  
**Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN**)  
**Authorization Posture:** Offline engineering + read-only `-VerifyOnly` only (`0` new PBS submissions; `cumulative_pbs_submissions = 124` preserved).  
**Predecessor Review:** `HND-METHODC-CASE3-PKG312-N1RES1427007-REVIEW-20261209-001` (`APPROVE / CONTINUE`, `ed25429f93234006e7cb69e6e883158c36f8b4d3`).

---

## 1. Executive Summary

All five Muse requirements (`REV312-N1RES-LIVE-G01` through `REV312-N1RES-LIVE-G05`) are closed offline with **zero** new PBS submissions and **zero** modifications to the frozen historical `1427007` audit artifacts, frozen UELs (`DF936C9F...`, `244B5A2C...`), shared GP engine (`6B421EB1...`), or Codex's `release/Adaptive_Remeshing_PFF/` workspace:

1. **Root Cause Fixed & Regression-Tested (`G01`–`G03`):**
   - [`audit_n1_res_1427007_streaming.py`](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/audit_n1_res_1427007_streaming.py) (`7EC574B8...`) fixed the historical `front.get("connected_elem_ids", [])` key omission via `extract_strict_connected_and_active_metrics(...)` (requiring `front["connected_elements"]` + exact cardinality equality) and separated authoritative committed `d_comm` (`0` overshoots, `0` undershoots across all `801` increments) from diagnostic FIL `d_fil` (`461` 1-ULP `1.0000000000000002` roundoffs, `max |d_fil - d_comm| = 2.220e-16`).
   - Full `801`-increment recomputation on `mlogin01` (`469.8s`, zero solver runs) written separately as `*_r1.*` verified:
     - **Notch-connected vs total active `d >= 0.5` elements:** `169 -> 263` connected (`263` total active, zero isolated damaged islands).
     - **True non-zero connected core size:** `terminal_conn_core_h_max_mm = 0.10450943 mm` (`h/l0 = 0.3667 <= 0.5`).
     - **Newly refined halo penetration (`N1_RES` `972`-element halo):** `max_conn_halo_broken = 0`, `max_active_halo_broken = 0` at `(2, 800)`. The `N1_RES` halo begins `> 1.918 mm` ahead of the `(2, 400)` donor tip; after `+0.811 mm` live advance (`11.168 -> 11.979 mm`), the `2.286 mm` buffer (`>= 1.0 mm`) remained in the already-resolved zone and all `972` newly refined halo elements remain ahead of the front.
     - **Reconciled `(2, 800)` causal donor parity:** `PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz` matches `PK_C3_N1_RES_INCR_U_terminal_state_inc800.npz` byte-exact (`C7088C943E9270BD20E6F1BB162552AD39FC9E99F887E34625008906CF52C3D6`, `0.0` diffs across `u, d, lb, lam, h`).
2. **Cycle 2 Offline Adaptive Preparation (`N1_RES -> N2_RES`, `G04`–`G05`):**
   - [`prepare_case3_n2_res_adaptive.py`](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/prepare_case3_n2_res_adaptive.py) (`1C37C505...`) refined strictly from `(2, 800)` committed state (`0` future fields): `12,208 -> 12,873` elements (`+665`, `+5.45%`; `9,487 Q4 + 3,386 T3`; `core_h_max = 0.1045 mm`, `front_halo_h_max = 0.1421 mm`, `h/l0 = 0.4985 <= 0.5`; `min detJ = 4.473e-4`).
   - **Shared GP History Transfer (`6B421EB1...`):** `41,334/41,334` GPs (`100.0%`), `0` fallbacks, `0` exceptional mappings, `max_extrapolation_distance = 0.3169872981`.
   - **No-Healing Across All `35,236` Common Points:** `restart_lb - donor_d >= -9.371e-14` (`0` violations `< -1e-7`); `offline_equilibrated_d - donor_d >= -2.798e-14` (`0` violations `< -1e-7`).
   - **Offline Sparse Coupled PDAS Hold Prediction:** `donor RF2 = 3.446433 kN -> Hold RF2 = 3.444372 kN` (**`-0.0598%`**, `<= 5.0%` band `[3.274111, 3.618755] kN`), `ru_free_max = 3.775e-14 kN`, `stat_inf = 2.082e-17 kNmm`, `phi_inf = 7.589e-18 kNmm` (note: staggered `u<->d` outer Picard hit `max_stag=300` while monolithic PDE/PDAS residuals satisfied `<= 1e-13`; live Abaqus `*STATIC` uses monolithic coupled Newton-Raphson).
   - **Resource & Continuation Calibration (`G05`):** Configured `Step-2-Advance` `*STATIC, RIKS` with `du2 = +0.025 mm`, `riks_init_arc = 0.02`, `riks_max_arc = 0.05`, `INC = 450`. Calibrated linearly from `1426939` (`420` incs, `7.06 GB`, `14.35 min`) and `1427007` (`801` incs, `14.23 GB`, `56.60 min`), predicting `~7.78 GB` disk output, `~8.45 GB` PBS cgroup page-cache footprint (`<< 16 GB`), and `~33.6 min` walltime (`<< 4 h`).

---

## 2. Verified Tests & Read-Only Preflight

- `py -3 -m pytest tests/unit/test_case3_package312_n2_n3_hpc.py -q`: **14 passed in 10.95s** (includes positive/KeyError/ValueError regression tests for `extract_strict_connected_and_active_metrics`).
- `scripts/hpc/Invoke-Mode1Execution.ps1 -ManifestPath ...\M1_MC_C3_N2_RES_AUTHORIZATION.json -VerifyOnly`: **`TECHNICAL_PREFLIGHT_PASS: datachecks=BOOTSTRAP_DC_READY__SOLVE_PENDING; active jobs=0; login notifications verified; compute delivery=UNRESOLVED`** (`0` submissions executed; remote files staged on `/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_adaptive/`).

---

## 3. Artifact Hash Manifest

| Artifact (Repo-Relative) | SHA-256 (Upper) |
| :--- | :--- |
| `scripts/validation/audit_n1_res_1427007_streaming.py` | `7EC574B884B43E78C3502317DA000636AE11914A36EEC1FD2B64E2D29969F5C5` |
| `scripts/validation/prepare_case3_n2_res_adaptive.py` | `1C37C5055CA0D86B549B65DE50A6736E133472135BA9FD10D54823A79993BD8E` |
| `scripts/validation/plot_n1_res_r1_and_n2_res_prep.py` | `BA8EAD9B8B09E00E860A1749729822B7EEA97D839A0196644ECF58BD249367EF` |
| `tests/unit/test_case3_package312_n2_n3_hpc.py` | `BB2AD8B9A0964B22235CB4AE9C923CDB9E5C1BD825B33C12868BB28D3DD41FE7` |
| `results/validation/evidence_stage_n2_1427007_n1_res_solve/n1_res_1427007_scientific_audit_r1.json` | `A5D90DE614B347BA5B3666A231E55D44E51D1190364CF39ADD71943CD0D87282` |
| `results/validation/evidence_stage_n2_1427007_n1_res_solve/n1_res_1427007_chronological_audit_r1.csv` | `E8713368A1665B7A5C1D8A96D5A698EF5A9B1E5305D7EF5F1E832F091E42FF26` |
| `results/validation/evidence_stage_n2_1427007_n1_res_solve/n1_res_1427007_connected_membership_r1.json` | `BF42B4EBDF218F7532C13383C7804EE66AEA0C04F0C1157591181A70836E968B` |
| `results/validation/evidence_stage_n2_1427007_n1_res_solve/PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz` | `C7088C943E9270BD20E6F1BB162552AD39FC9E99F887E34625008906CF52C3D6` |
| `results/validation/evidence_stage_n2_1427007_n1_res_solve/audit_1427007_log_r1.txt` | `5FFA5B90FE1F313D6F7485DE6A7F5BF1C87AC1532346B18A55E778D31BBA1498` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/PK_C3_N2_RES_INCR_U.inp` | `A3BB0688F2CC62CC15AF0645BEA8776F9F3E1C5D2FEB80CA94E4631FBD83A69F` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/PK_C3_N2_RES_INCR_U_transferred_state.npz` | `E1E31B61EA13B5070611814371186DB364DF73AFB2277FA6E66623BDA7FAB1AE` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/n2_res_preparation_audit.json` | `639186EE1C10D098FE47D7BE6046D123E45313E83B6C1CD4845349C374BB4F02` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/n2_res_lineage_and_membership.json` | `D3EA6FAFE05FCFF888856C4CC1FDA875B3A215881EE581AA7F4BADA7A1AFF58C` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/f1852_marking_ids.json` | `6B918CABDEADCB23C9DE0F7B08C97EA2EF583FAF7F2CAE647C563BC4F000C8AB` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/M1_MC_C3_N2_RES_AUTHORIZATION.json` | `E036EB8CDE289E586908446EF88AADAD3CDB2BCD2D98836386F30FC2567B0A82` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/submit_M1_MC_C3_N2_RES_DC.pbs` | `2695CD631892304779301944BC98441E218A7E886047B980EAB2F99C94130D3E` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/submit_M1_MC_C3_N2_RES_SOLVE.pbs` | `632AB6B07D3EB82D40317D57A7A0D39B37511EEAE2DD570EDF81D0391BA8827D` |
| `results/figures/method_c_case3_n1_res/fig_n1_res_1427007_r1_connected_and_halo_fix.png` | `A3094C2203116DF34E93F8C49E93E9636B324774DD55673F437D4AB4C4A8E0B8` |
| `results/figures/method_c_case3_n2_res/fig_n1_res_to_n2_res_lineage_and_hold.png` | `0F0158391E27CB0CA05D229EBC226B8BFA9AF4988AD9B278F224B120BA09B12E` |

---

## 4. Requested Bounded Execution Scope (`HND-METHODC-CASE3-PKG312-N2RES-PREP-20261209-001`)

1. **`M1_MC_C3_N2_RES_DC`** (`1` CPU, `16` GB, `1` h, `entry_imfdfkmq`, `max_submissions = 1`, `automatic_retry = false`, `124 -> 125`), executed exclusively via `scripts/hpc/Invoke-Mode1Execution.ps1` on manifest `E036EB8CDE289E586908446EF88AADAD3CDB2BCD2D98836386F30FC2567B0A82`.
2. **`M1_MC_C3_N2_RES_SOLVE`** (`1` CPU, `16` GB, `4` h, `entry_imfdfkmq`, `max_submissions = 1`, `automatic_retry = false`, `125 -> 126`), **gated on fresh authenticated `M1_MC_C3_N2_RES_DC` PASS (0 errors, `license4` verified)** and dependent predecessor review if requested by Muse.
3. `CASE3-ENERGY-01` remains **OPEN**. `release/Adaptive_Remeshing_PFF/` remains untouched under Codex ownership.
