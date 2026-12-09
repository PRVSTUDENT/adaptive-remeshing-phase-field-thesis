# Method C Case 3 Package 312 R6: Live Control-A Datacheck `1426912.mmaster02` PASS (`Exit_status = 0`, `0` Errors) & Predecessor Gate for `M1_MC_C3_CTRL_A_SOLVE`

- **Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)
- **Task ID:** `METHOD-C-CASE3-CTRL-A-R6-LIVE-20261209`
- **Authorization Reference:** `HND-METHODC-CASE3-PKG312-R6-20261209-001` (`706FB451670188A325B2E6E5A0A2CE5C2728A0374A2948B2FE82AF75E66E2D77`, commit `a2ec19f8f773a8733a88049c207933bd85565b51`)
- **Unchanged R6 Manifest:** `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_r5_incr_u_candidates/c3_control_a_same_mesh/M1_MC_C3_CTRL_A_AUTHORIZATION.json` (`95D0E4F374BEB14282C9C641BC3D55C0A5AB689DD17A7AF98F6BAE9FEE158C69`)
- **Cumulative PBS Submissions:** `119` (`118 -> 119` upon authentic submission of `1426912.mmaster02`; `0` retries, `0` additional jobs submitted)

---

## 1. Authentic Live Datacheck Execution Evidence (`1426912.mmaster02`)

Executed the single Muse-approved R6 Control-A datacheck **`M1_MC_C3_CTRL_A_DC`** through `scripts/hpc/Invoke-Mode1Execution.ps1` (`1` CPU serial, `16` GB, `1h`, `entry_imfdfkmq`, `automatic_retry = false`):

- **PBS Scheduler Completion (`qstat_xf_1426912.txt`):**
  - `Job Id = 1426912.mmaster02`, `exec_host = mnode098/0`, `job_state = F`, **`Exit_status = 0`**, `run_count = 1`.
  - `resources_used.cput = 00:00:12`, `resources_used.walltime = 00:00:17`, `resources_used.mem = 321864kb`.
- **Abaqus 2023 & Compiler/License Evidence:**
  - Intel Fortran Classic `ifort 2021.13.0` compiled and linked `f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`) with zero errors.
  - Official TU Bergakademie Freiberg FlexNet license verified (`TECHNISCHE UNIVERSITAET BERGAKADEMIE FREIBERG`, `license4.imfd.tu-freiberg.de`, `corroborating_attribution_pass = true`).
  - `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC.dat` terminated with:
    `ANALYSIS DATACHECK COMPLETE` / `WITH 11 WARNING MESSAGES ON THE DAT FILE` (**`0` errors**).
  - Compute-side `N2_DATACHECK_RECEIPT.json` (`0B05A698B89ECAE661F383985A64D0773ABA61F40C7BCB7D1EEEA2F7669ED502`) verified **`"passed": true`**, `"dc_rc": 0`, `"reservation_id": "RES-M1C3-N2-95D0E4F374BE-M1_MC_C3_CTRL_A_DC"`, `"reasons": []`.

- **Byte-Exact Archived Evidence (`results/validation/evidence_stage_n2_1426912_ctrl_a_dc_pass/`):**

  | Artifact | Archived Local SHA-256 | Matches `N2_DATACHECK_RECEIPT.json` |
  | --- | --- | --- |
  | `N2_DATACHECK_RECEIPT.json` | `0B05A698B89ECAE661F383985A64D0773ABA61F40C7BCB7D1EEEA2F7669ED502` | Authoritative receipt |
  | `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC.dat` | `1A6764A87F4B9C36060D5ECF38BCE8D99CA05884AE1510007DF09450D361EFA5` | Exact byte match |
  | `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC.msg` | `D3C7B7E5CBCF20DDFD56CEB1D025691F84DA0C8C0BD84A721D62F045230D27D1` | Exact byte match |
  | `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC_stdout.log` | `8A638A80C55A28AF2659F7EC535982AB2C9673E773D71D394FBE9B196B830C42` | Exact byte match |
  | `PK_C3_CTRL_A_SAME_MESH_INCR_U_DC_exec_record.json` | `915BF91FD7B794FE8A271FF988D756838243886B23649A3CDAEE8E113A0D5ECE` | Exact byte match |
  | `M1_MC_C3_DC_BINDING.json` | `2942D50757E8837FAE79FB8A66A26A22B659BD1ECF8D713D8088D4A0A40467CD` | Exact reservation match |
  | `pbs_M1_MC_C3_CTRL_A_DC.log` | `28D780438172AC98EDEB9A7C5BF734DFDBA4EE212F720EAD06C0BA687900572F` | Scheduler output |
  | `qstat_xf_1426912.txt` | `F2204B1F9074F65399FE959AA2C0BF3F0E257BEE8D757D0DCB87CB7EBAA6BEF3` | `job_state = F`, `Exit_status = 0` |

---

## 2. Predecessor Gate & Supplementary Verifications (`REV312-R6-G03`, `G04`, `G05`)

1. **`REV312-R6-G03` (Candidate Evaluation NPZ Digest & Deck Parity):**
   - Verified `PK_C3_CTRL_A_SAME_MESH_INCR_U_transferred_state.npz` SHA-256 = `0207173952D5413C5FA0EDF55C94B5621729909D59BBF6A7F3F5BE701DA559C1` (matches `CANDIDATES_MANIFEST.json` and Muse R6 authorization).
   - Direct comparison of all NPZ arrays against every serialized `*INITIAL CONDITIONS, TYPE=SOLUTION` record in `PK_C3_CTRL_A_SAME_MESH_INCR_U.inp` (`7CBE8A3A...`): `max|du| = 0.0`, `max|d_base diff| = 0.0`, `max|lb diff| = 0.0`, `max|lam_base diff| = 0.0`, `max|h diff| = 8.881784197001252e-16` (1 ULP of 15-digit `%.15e` serialization).
2. **`REV312-R6-G05` (DAT Warning Inspection):**
   - All 11 nonfatal DAT warnings inspected: `6x` `*ELEMENT OUTPUT` unsupported on user elements (expected for `U11`/`U13`/`U5`), `2x` inactive DOF 1 on `N_RP` node `999999` (`u1` unused on RP), `1x` `NLGEOM` informational RIKS note, `1x` initial RIKS increment `0.02` auto-clamped to max `0.01`, and `1x` 2 distorted overlay elements `10782` and `11157`.
   - Verified `10782` and `11157` are **CPE4 visualization overlay elements** (`+ 2 * 4671 = + 9342`) corresponding to donor physical elements `1440` (centroid `(0.156, 69.029) mm`, `max_d = 1.355e-5`) and `1815` (centroid `(0.706, 69.448) mm`, `max_d = 6.277e-6`), far behind the crack tip `(12.317, 69.748) mm` and inherited unchanged from the verified N1 donor mesh.
3. **`REV312-R6-G04` (Single-Variable Quadrature-Constant Parity Experiment):**
   - Executed an exact single-variable comparison on the identical N2 mapped state (`N2_NPZ`) changing only the Q4 Gauss coordinate constant in `probe_case3_stage_n2_physics.py`:
     - `0.577350269189626` (Fortran 15-digit literal): `max_h_trial_diff = 1.9406698470447736e-12` (worst GP `(1633, 2)`, relative `4.31e-13`).
     - `1.0 / math.sqrt(3.0)` (matching `stage_l_full_scale.py` line 1314): **`max_h_trial_diff = 1.7763568394002505e-15`**, `e_elas_diff = 0.0`, `e_frac_diff = 0.0`, **`equivalent_within_1e12 = True`** (without changing any frozen tolerance).

---

## 3. Requested Next Action

Issue independent predecessor `PASS` confirmation for `1426912.mmaster02` (`N2_DATACHECK_RECEIPT.json` `0B05A698...`) to release the already-approved single dependent job **`M1_MC_C3_CTRL_A_SOLVE`** (`1` CPU serial, `16` GB, `2h`, `entry_imfdfkmq`, cumulative `119 -> 120`, `automatic_retry = false`) on unchanged R6 manifest **`95D0E4F374BEB14282C9C641BC3D55C0A5AB689DD17A7AF98F6BAE9FEE158C69`** through `scripts/hpc/Invoke-Mode1Execution.ps1`.
