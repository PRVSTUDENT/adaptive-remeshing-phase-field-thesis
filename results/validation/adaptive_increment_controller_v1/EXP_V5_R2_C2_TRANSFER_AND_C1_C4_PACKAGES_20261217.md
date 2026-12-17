# Method C — `EXP_V5_R2` Case 2 (`1429595`) Offline FIX-13 Transfer & Case 1 V7 / Case 4 V4 Packages (`2026-12-17`)

- **Model**: `Gemini 4 Hydrogen (High)`
- **Reviewed predecessor**: [`HND-C22R-ADAPTINC-ENTRYQ-20261217-015`](HND-C22R-ADAPTINC-ENTRYQ-20261217-015.validated-review.json) (`APPROVE / CONTINUE`, SHA-256 `1E6B7E82D176C5343551BBEE08E01B56173D9CA4CFD71CCEC3A9951B9493464D`)
- **Governance status**: `0` live controller edits beyond `16c12e232d9b67be514e05590e28a033f9f6a08d`; `0` new PBS submissions; `0` active cluster jobs; frozen UEL `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` preserved; `1429595.mmaster02` `G_CKPT_06 FAIL` preserved (`G_CKPT_AUDIT_1429595_C2_V4_R2_HOLD.json`, `77DE36A0...`).

---

## 1. Authentic `1429595.mmaster02` (`Case 2 V4`, `EXP_V5_R2`) Offline FIX-13 Transfer & Re-Equilibration

- **Script**: `results/validation/adaptive_increment_controller_v1/isolated_case2_1429595_fix13_transfer.py` (`F7B7901DE6160A3F658A618F84FF2CBA02614181DA5C35FB2D618282161FB582`)
- **JSON Report**: `results/validation/adaptive_increment_controller_v1/REAL_1429595_CASE2_FIX13_TRANSFER_REPORT_20261217.json` (`28817E114F39BC60B6A5D4FDF801C84A748ECB5BFDB8DC449608DB6D5DA7A1B4`)
- **Visual Comparison**: `results/validation/adaptive_increment_controller_v1/figures/fig_case2_1429595_donor_vs_fix13_transfer.png` (`33E844D42A4AE214AEA7CE2D3A2D2D4AF3D520C963ADF3352FE7019C226E7071`)

### 1.1 Donor Snapshot (`1429595.mmaster02`, Step 1 Inc 500, `t = 1.000`, `u2 = 0.006950 mm`)
- Source snapshot `cb_committed_state_v3.bin` (`8612C668EFA642202DE6FE4E024B6AAA280D184CC5399E63D236611C22DA3948`), `imix=8` verified; paired with 64-bit `.dat` `U1/U2` (`RF2 = 0.71156698 kN` `.dat`, discrete donor `0.7115669050 kN`).
- Mesh: `3,010` nodes, `2,832` Q4 + `74` T3 = `11,402` active Gauss points; `E_el = 2.472695e-03 kN*mm`, `E_fr = 1.526726e-04 kN*mm`, `H_int = 2.803704e-03`, `POS_M_int = 2.800906e-03`, `max_d = 0.5855`.

### 1.2 Offline FIX-13 Receiver & Transfer Diagnostics
- FIX-13 refined `87` marked parents -> `3,308` nodes, `3,087` Q4 + `80` T3 = `12,428` active GPs, `57` hanging ties, `CERTIFIED` (`certified_area_fraction = 1.0`).
- **Pre-reeq H-lift (`C` vs `B`)**: `1,371 / 12,428` GPs (`11.03%`: `1,363` Q4 + `8` T3) lifted by `H := max(H_transferred, POS_M_receiver)`, eliminating all pre-reeq `POS_M` violations (`1,371 -> 0`; legacy `A` had `1,443`).
  - Positive absolute H-lift (`n = 1,371`): `min = 4.161e-14`, `p50 = 2.297e-09`, `p90 = 7.137e-04`, `p95 = 1.716e-03`, `p99 = 6.915e-03`, `max = 1.4907`, `mean = 4.541e-03`.
  - Positive relative lift (`(H_after - H_before) / max(H_before, eps)`): `p50 = 7.376e-07`, `p90 = 4.076e-02`, `p99 = 2.594e-01`, `max = 1.2090`, `mean = 1.664e-02`.
  - Cross-flank violations: `0`; fallback count: `0`; legacy `A` attenuated `80` T3 GPs (max attenuation `0.01907`).

### 1.3 Fixed-Load Re-Equilibration Comparison (`u2 = 0.006950 mm`)

| Variant | Pass Mode | Converged | `RF2` Change vs Donor | `E_el` Change | `E_fr` Change | `max_d` | `d/H` Healing Violations | Pre/Post `POS_M` Max Viol | Notes |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `A_legacy_gap_tg06_buggy` | Single-pass fixed-`H` | `True` (`2` iters) | `-1.531%` | `-1.531%` | `+6.410%` | `0.6258` | `0 / 0` | `1443 / 3.807` | Adm=`False` (`+6.41%` `E_fr`); T3 attenuated |
| `B_gap_tg06_fixed_only` | Single-pass fixed-`H` | `True` (`2` iters) | `-1.532%` | `-1.532%` | `+6.429%` | `0.6258` | `0 / 0` | `1371 / 3.807` | Adm=`False` (`+6.43%` `E_fr`); T3 exact |
| `C_gap_tg06_fixed_plus_posm_lift` | Single-pass fixed-`H` | `True` (`2` iters) | `-1.763%` | `-1.763%` | `+8.962%` | `0.7295` | `0 / 0` | `0 / 4.064` | Adm=`False` (`+8.96%` `E_fr`), `mech=3.55e-15`, `kkt=3.39e-20` |
| `A_legacy_gap_tg06_buggy` | Full staggered coupled | `False` (`80` iters) | `-18.746%` | `-18.746%` | `+216.127%` | `1.0000` | `0 / 0` | `1443 / 6.54e-13` | Supercritical advance at fixed `u2` |
| `B_gap_tg06_fixed_only` | Full staggered coupled | `False` (`80` iters) | `-18.721%` | `-18.721%` | `+215.820%` | `1.0000` | `0 / 0` | `1371 / 7.11e-13` | Supercritical advance at fixed `u2` |
| `C_gap_tg06_fixed_plus_posm_lift` | Full staggered coupled | `False` (`80` iters) | `-20.160%` | `-20.160%` | `+229.862%` | `1.0000` | `0 / 0` | `0 / 9.09e-13` | `mech=3.55e-15`, `kkt=3.83e-06` |

### 1.4 Honest Findings Flagged Before Case 2 Remeshing
1. **Staggered fixed-load supercritical advance**: At `u2 = 0.006950 mm` (`donor max_d = 0.5855`), FIX-13 halves tip element size (`h`), reducing discrete numerical toughness $G_c(1 + h/(2l_0))$ and triggering supercritical crack growth (`max_d -> 1.0`, `RF2 -20.16%`) during coupled fixed-load re-equilibration, hitting the `80`-iteration cap. Wait for natural earlier/softer remesh threshold vs tolerance/coupled re-equilibration handling before qualifying Case 2 multi-step remeshing.
2. **Hole-boundary chord-midpoint effect**: `29` marked parent elements lie within `r < 0.12 mm` of the Case 2 hole center `(0.65, 0.65)` (`r = 0.10 mm`); straight midpoint bisection places hanging/edge nodes slightly inside the true circle (`min_receiver_node_radius_to_hole_center_mm = 0.0994869 mm`, `-0.513 um`, `hole_interior_untouched = false`). Circular arc snap-back on circular hole boundaries will be evaluated before actual Case 2 remeshed PBS execution.

---

## 2. Offline `EXP_V5_R2` Case 1 V7 & Case 4 Seven-Hole V4 Packages + Stage-1 DC Candidate

- **Package builder**: `results/validation/adaptive_increment_controller_v1/build_exp_v5_r2_c1_c4_packages.py` (`BBF8A975A8577E781EAD37B067CD165A348D9FE042CF58FB24637A6646B0BFFB`)
- **Candidate builder**: `results/validation/adaptive_increment_controller_v1/build_exp_v5_r2_c1_c4_stage2_candidate.py` (`1F4A34D821C0C3EECFC98C674CEDD0FBC76F1CE2A81D64BD280EB15F51101C51`)
- **Candidate summary**: `results/validation/adaptive_increment_controller_v1/controller_exp_v5_r2_c1_c4_dc_candidate/CANDIDATE_SUMMARY.json` (`81BB4CB5F5CB04E5774BEBD7DFA39487F43B228EBEDE7EB3E5E0983AB78F297A`)

Both packages surgically swap `USER=...` from `EXP_V5_R1` to `EXP_V5_R2` (`f42_mixed_uel_committed_obstacle_exp_v5_r2.for`, SHA-256 `3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`, anchor `22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111`) with identical mesh, BCs, physics, load/hold schedules, `DAT` output frequency, `entryq -> shortq (12h max)` routing, and `cb_obstacle_v1.txt`:

1. **`P0_CASE1_V7_R2_HOLD`** (`P0_case1_c00_exp5_r2_donor_v7_entryq/{dc,solve}`):
   - Deck `PK_C1_C00_EXP5R2_DONOR_V7.inp` (`1F228A229A0F5B1B6341FDFD39C762FF5EDEC6A27FEFC990202416011E46AFDD`), `2,906` elements, `2,988` nodes, `u2_hold = 0.0086 mm`, `50` hold increments, `obst_txt` `D0CB1932...`.
   - Stage-1 DC `PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC` (`1h`): manifest `F6DFA21EFCE3A7205C31ABEF5F7DF510E8713DB79455072FDE25AA71DCA47CA9`, PBS `F296E11243E4D38972177B6297A1B05AE7149EAA57F1152FE1188382CE95D2AE`.
   - Offline Stage-2 SOLVE `PK_C1_C00_EXP5R2_DONOR_V7_EQ` (`2h`): manifest `2359B52876F1038A292A525222AA861ED467A5FF56987204E796EC0E2C48C997`, PBS `C77306789CDB8C44482CD0473BC42CE2BD53FC2651B354D225A2647C7A456218`.
2. **`P2_CASE4_V4_R2_HOLD`** (`P2_case4_exp5_r2_seven_hole_v4_entryq/{dc,solve}`):
   - Deck `PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp` (`84CEAC639C67638562AB0047845703DCE64BBC494AB6623376D01E6B83A5340C`), `2,566` elements, `2,688` nodes, `u2_hold = 0.00652 mm`, `100` hold increments, `obst_txt` `185D9987...`.
   - Stage-1 DC `PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC` (`1h`): manifest `249E4EDC5E6CC21FE03CD51911A7AC7E0E1460836F8669F1EC43F370138B3CF1`, PBS `76E057134C9E6B0CB1970D997AAF13DEDE10404FB527929496DCF0C725AEF9BD`.
   - Offline Stage-2 SOLVE `PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ` (`4h`): manifest `9C7788082085676CADEDB21221EE0F8F5D7C8AC79704FFD18563E50D51C4A683`, PBS `58E541C8DF2703AF822CEBBDC8DBA9DFADFF3A17A5C8EBBC4C6643BDE3C72BE8`.
3. **3-File Stage-1 DC Candidate** (live unchanged; `Submit-Mode1Batch.ps1` already whitelists `3DCE168B...`):
   - `exp_v5_g0_patch_trust_root.py`: before `8154D6521A09A69E33478E8456877B8418E8B000B54260AAAC2D82B9B7495AAE` -> after `5822E1DA0AE522969FA76711AE78E860BEC45F5099E7782014B6711C20E985EA`
   - `preflight_package49_authorization.py`: before `97B6F726D0EB62BA77164E0C87231FA648878E413E0DA356848DA6E0FF4971B4` -> after `ED088744538FA5A03F8A996BA23312A19E5BF7E2BFA4457C8DFA6A416A522E39`
   - `Invoke-GuardedSsh.ps1`: before `FB04BF9D9A002D8EF478D9566BAFCAA04BCBFD13B2134161BCA043A9E6DA4306` -> after `519D2D7DC1E17194048F8E775DB702CE5DF07ED194941692E65E9A4F84734CF5`

## 3. Verification
- `py -m pytest -v results/validation/adaptive_increment_controller_v1/tests/test_exp_v5_r2_c1_c4_and_1429595_transfer.py results/validation/adaptive_increment_controller_v1/tests/test_exp_v5_r2_candidate.py -k "not test_case2_v4_packages_candidate_and_stage2_roundtrip"`: **`7 passed, 1 deselected in 3.71s`** (`3/3` in `test_exp_v5_r2_c1_c4_and_1429595_transfer.py`, plus `4/4` R2 UEL unit/chatter/parity/gfortran tests in `test_exp_v5_r2_candidate.py`; `test_case2_v4_packages_candidate_and_stage2_roundtrip` was deselected because live controller files reflect the authorized post-`HND-014` deployment).
