# Method C Consolidated Report (HND-018 Package)

**Date**: 2026-12-17  
**Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`  
**Scope Executed**: Bounded offline & package preparation scope authorized by `HND-C22R-ADAPTINC-ENTRYQ-20261217-017` (`0` live controller edits, `0` new PBS submissions, `0` modifications to frozen UEL `CE8D5EDC...` or physics parameters `E=210, nu=0.3, Gc=0.0027, l0=0.0075, k=1e-7`).

---

## 1. Case 1 V7 (`1429623.mmaster02`) Offline FIX-13 Causal Transfer & Re-Equilibration

- **Script / Report / Figure**:
  - [isolated_case1_1429623_fix13_transfer.py](results/validation/adaptive_increment_controller_v1/isolated_case1_1429623_fix13_transfer.py)
  - [REAL_1429623_CASE1_FIX13_TRANSFER_REPORT_20261217.json](results/validation/adaptive_increment_controller_v1/REAL_1429623_CASE1_FIX13_TRANSFER_REPORT_20261217.json) (SHA-256 `42AA13E4440D4372EF8220AEF59A2FF0198D2BE967DC77FCC00A519B997AF0EA`)
  - [fig_case1_1429623_donor_vs_fix13_transfer.png](results/validation/adaptive_increment_controller_v1/figures/fig_case1_1429623_donor_vs_fix13_transfer.png) (SHA-256 `1B4B672E2EFED2F96D8A76DE35DDD4F6721F67BFBEADFB194F6F28514AA6FDCB`)
- **Authentic Donor (`1429623.mmaster02`, Step 1 Inc 500, `t=1.0`, `u2=0.008600 mm`)**:
  - `RF2_dat = 1.0560382 kN`, `discrete_rf2_top = 1.0560383 kN`, `max_d = 0.666157`, `E_el = 0.0045410 kN*mm`, `E_fr = 0.00031661 kN*mm`, `2,906` elems (`2,818` Q4 + `88` T3), `11,360` GPs.
- **FIX-13 Receiver & Variant C (`GAP-TG-06` fixed + `POS_M` lift)**:
  - `56` marked parents -> `3,180` nodes, `3,074` elems (`2,986` Q4 + `88` T3), `12,032` active GPs, `36` hanging ties, `CERTIFIED` (`1.0`), `0` cross-flank violations.
  - `POS_M` lifted `1,710 / 12,032` GPs (`max_lift = 0.1350`, reducing pre-re-eq `POS_M` inconsistency to `0.0`).
  - **Single-pass fixed-H re-equilibration**: **`admissible = True`** (`RF2 = 1.042847 kN`, `-1.249%`; `E_el -1.249%`; `E_fr +3.671%`; `max_d = 0.666157`; `0` d/H healing viols; `mech = 4.44e-15 kN`; `kkt = 1.52e-20 kN*mm`).
  - **Full staggered coupled re-equilibration (diagnostic)**: hit `80`-iteration cap (`RF2 = 0.870635 kN`, `-17.556%`; `E_fr +172.397%`; `max_d = 1.0000`; `0` healing viols), consistent with Case 1 late-load `u2 = 0.008600 mm` operating at reduced numerical $G_c(1 + h/(2l_0))$ once $h$ halves from coarse `2,906` to refined tip.

---

## 2. Case 4 Seven-Hole V5 Pre-Peak Donor Package (`u2_hold = 0.006350 mm`)

- **Calibration Basis (`1429624.mmaster02`, Case 4 V4)**:
  - V4 trajectory extracted from `.dat` and `odb_extract.json.gz` located true peak at **Inc 852 (`u2 = 0.00641577 mm`, `RF2 = 0.807447 kN`, `max_u3 = 0.521338`)**, with `max_u3` crossing `0.50` at **Inc 840 (`u2 = 0.00639006 mm`, `RF2 = 0.807134 kN`, `max_u3 = 0.504182`)**, so V4's `u2_hold = 0.006520 mm` was `0.104 um` (`0.000104 mm`) past peak (`RF2 = 0.557141 kN`, `max_u3 = 1.0`).
- **V5 Calibration (`PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp`, SHA-256 `F528B89A2964...42E778`)**:
  - `build_exp_v5_r2_c4_v5_prepeak.py` lowers `u2_hold` cleanly from `0.006520 mm` to **`0.006350 mm`** (`0.066 um` safely pre-peak), `u2_knee = 0.005000 mm` (`RAMP_HOLD_C4_V5` ratio `0.7874015748031497`), `dt = 0.001`, `100` hold increments `t=0.90..1.00`, preserving `EXP_V5_R2` (`3DCE168B...`), `*CONTROLS LINE SEARCH=4`, and all V4 mesh/obstacle contracts (`2,566` elems, `2,688` nodes).
  - Stage-1 DC manifest (`PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC`, `1h`, `entryq`): `9340C9FE2AED54567461C06139DFC2FCF4F8997900584845B4D82CDD5E624E83`.
  - Offline Stage-2 SOLVE manifest (`PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ`, `4h`, `entryq`, unregistered): `23609693B5630102AB7C84186D7DD0F95A5D341F0E63D9BEB4358C275434270E`.

---

## 3. Integrated Case 2 Earlier-Load Multi-Cycle Forward Propagation Pilot & Cycle-1 Abaqus Package

- **Script / Report / Figure**:
  - [isolated_case2_integrated_multicycle_pilot.py](results/validation/adaptive_increment_controller_v1/isolated_case2_integrated_multicycle_pilot.py)
  - [CASE2_INTEGRATED_MULTICYCLE_PILOT_REPORT_20261217.json](results/validation/adaptive_increment_controller_v1/CASE2_INTEGRATED_MULTICYCLE_PILOT_REPORT_20261217.json) (SHA-256 `A2FADDDC2F2286DCE5F6ABAEF4D5890E51B4E1CD8E8F2491E069DD0F7B345238`)
  - [fig_case2_integrated_multicycle_pilot.png](results/validation/adaptive_increment_controller_v1/figures/fig_case2_integrated_multicycle_pilot.png) (SHA-256 `05535E590F730E823FE6266D6AE66B01043961B7A32B5294EC3644C00055E016`)
- **Explicit Branch Distinction (`max_d < 0.50` vs `max_d >= 0.50`)**:
  - Before Cycle 1 at `u2 = 0.00550 mm`, `max_d` is `0.3045` (`1429595` Inc-190) / `0.3058` (offline backend) — below F1852's `0.50` damage-envelope threshold. Cycle-1 marking explicitly runs under `RECOVERED_STRESS_FALLBACK_OFFLINE_ZZ_PROXY` (ZZ-style recovered Mises stress error proxy, explicitly distinguished from native Abaqus linear/recovery `*ELEMENT OUTPUT MISESERI` from `1423235.mmaster02`, `f1730_case2_recovery_telemetry.json`, where `miseseri_max = 1357.85`, `contrast_boundary_ligament_vs_bulk = 8.50`).
  - Following Cycle-1 refinement (`2,906 -> 3,260` elems) + circular-hole arc snap-back (`31` snapped midpoints, `0` Jacobian rejections, `hole_interior_untouched = True`) + `GAP-TG-06` + `H := max(H_tr, POS_M)` and coupled fixed-load re-equilibration, `max_d` rises to **`0.6020`** (`Track A`, `RF2 -1.809%`, `0` healing viols) / **`0.6023`** (`Track B`, `RF2 -1.788%`, `0` healing viols), crossing `0.50` so subsequent increments operate under `DAMAGE_ENVELOPE`.
- **Track A (`1429595.mmaster02` Step-1 Inc-190, `t=0.3800`, `u2=0.0055014 mm`) -> Isolated Abaqus Cycle-1 Package**:
  - Built `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c01_exp5_r2_early_u0055_entryq/{dc,solve}` directly from the causal `1429595` Inc-190 transfer state (`3,260` elems = `3,183` Q4 + `77` T3, `3,439` nodes, `105` hanging ties, `EXP_V5_R2` `3DCE168B...`), holding at `u2=0.005501 mm` (`10` incs, `CONST_HOLD`, `LINE SEARCH=4`) then advancing monotonically via `*STATIC` + `LINE SEARCH=4` (no `RIKS`) to `u2=0.008500 mm`.
  - Stage-1 DC manifest (`PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC`, `1h`, `entryq`): `8DD394E6D7E342ACC7B31BD05B8F2BA9211C7FF1B6A336A951878C05D49E36ED`.
  - Offline Stage-2 SOLVE manifest (`PK_C2_C01_EXP5R2_EARLY_U0055_EQ`, `4h`, `entryq`, unregistered): `AB061E7C7EC176B6F60299E550C4A8BE6B0E15E8A185227D5166BA908FE0ED3F`.
- **Track B (Closed-Loop Multi-Cycle Forward Propagation in Offline Consistent Backend)**:
  - **Cycle 1 (`u2 = 0.00550 mm`, `2,906 -> 3,260` elems)**: `RECOVERED_STRESS_FALLBACK -> DAMAGE_ENVELOPE` (`max_d: 0.3058 -> 0.6023`, `RF2 -1.788%`, `E_el -1.788%`, `31` snapped hole nodes, `0` healing viols).
  - **Load Advance (`0.00550 -> 0.00580 mm`)**: `RF2 = 0.6055 kN`, `max_d = 0.7179` (`24` iters).
  - **Cycle 2 (`u2 = 0.00580 mm`, `3,260 -> 3,392` elems)**: Cumulative base-mesh refinement + nonmatching `M1 -> M2` state transfer + arc snap-back (`31` snapped hole nodes, `hole_interior_untouched=True`) + `GAP-TG-06` + `H := max(H_tr, POS_M)` -> **coupled staggered `admissible = True`** (`RF2 -0.072%`, `E_el -0.072%`, `E_fr +0.878%`, `max_d: 0.7179 -> 0.7199`, `0` healing viols).
  - **Post-Cycle-2 Propagation (`0.00586 -> 0.00592 mm`)**: Smooth peak at `0.00586 mm` (`RF2 = 0.6091 kN`, `max_d = 0.7940`) followed by forward propagation at `0.00592 mm` (`RF2 = 0.5661 kN`, **`max_d = 1.0000`**, crack tip `(0.5365, 0.5042)`, distance to hole `(0.65, 0.65)` rim reduced from `0.1114 mm` to **`0.0848 mm`**).

---

## 4. Isolated Stage-1 DC Controller Candidate & Readiness

- **Candidate Dir**: `results/validation/adaptive_increment_controller_v1/controller_exp_v5_r2_c4_v5_and_c2_c01_dc_candidate/`
- **Summary**: `CANDIDATE_SUMMARY.json` (`A2DDC71A02D20325E3D35E2BAEF5146DCADB5396F5968A3490682E512D98913D`)
- **Stage-1 DC Jobs Prepared for Independent Authorization**:
  1. `PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC` (`1h`, `entryq`)
  2. `PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC` (`1h`, `entryq`)
- Both Stage-2 SOLVE packages remain unregistered until Stage-1 DC PASS and subsequent bridge authorization.
