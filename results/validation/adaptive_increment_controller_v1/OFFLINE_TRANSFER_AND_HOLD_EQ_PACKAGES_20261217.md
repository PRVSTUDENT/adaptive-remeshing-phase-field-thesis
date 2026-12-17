# Method C Offline Real-Snapshot Transfer Verification (`1429465` -> FIX-13) & Hold-Equilibrated Donor Packages (`Case 1 V6`, `Case 2 V3`, `Case 4 V3`) — 2026-12-17

- **Directive**: `HND-C22R-ADAPTINC-ENTRYQ-20261217-008` (`APPROVE / CONTINUE`, archived `0C250521...`).
- **Execution Posture**: `0` new PBS submissions (`qstat` = `0`), `0` live edits (`f42_mixed_uel_committed_obstacle_exp_v5_r1.for` `40D3803C...`, `case3_single_job_orchestrator.py` `18491F56...`, `isoparametric_gp_transfer.py` `6B421EB1...`, `scripts/hpc/**`, `.agents/scripts/Invoke-GuardedSsh.ps1` all verified unchanged).
- **Model Used**: `Gemini 4 Neon (High)`.
- **Master Goal Status**: `OPEN`.

---

## 1. Isolated Transfer-Fix Integration & Real `1429465.mmaster02` Snapshot -> FIX-13 Receiver Verification

- **Isolated Driver**: `results/validation/adaptive_increment_controller_v1/isolated_transfer_driver_v2.py` (`BA268092...`)
- **Full Structured Report**: `results/validation/adaptive_increment_controller_v1/REAL_1429465_SNAPSHOT_FIX13_TRANSFER_REPORT_20261217.json` (`826E295A...`)
- **Authentic Donor State**: `1429465.mmaster02` (`Case 1 V5`, `Step 1 Inc 456`, `u2 = 0.0088500 mm`, `RF2 = 1.076112 kN`, `E_el = 4.761044e-3 kN*mm`, `E_frac = 3.629050e-4 kN*mm`, `max_d = 0.726540`, `2,988` nodes, `2,818` Q4 + `88` T3 = `11,360` active GPs, `imix8_digest_verified = true`).
- **Causal FIX-13 Refined Receiver**: `58` marked parent elements -> `3,186` nodes, `2,992` Q4 + `88` T3 = `12,056` active GPs, `36` hanging-node MPC ties, `continuum_certification_status = CERTIFIED` (`certified_area_fraction = 1.0`), `0` cross-flank violations.

### Pre-Re-Equilibration `H`-Lift Magnitude Distribution (`H := max(H_transferred, POS_M_receiver)`)
- **Legacy `GAP-TG-06` Bug Impact**: `88` triangle receiver GPs were attenuated (`max_attenuation = 0.010740`), lowering `H_integral` from `5.59474e-3` to `5.55339e-3` and causing `1,901` pre-reeq `H < POS_M` violations (`70` extra vs fixed transfer).
- **Candidate `POS_M` Consistency Lift**:
  - Activated **`1,831` / `12,056` GPs (`15.19%`)**: `1,813` Q4 GPs + `18` T3 GPs.
  - Pre-reeq `POS_M` violations reduced from `1,831` (`max = 0.175156`) -> **`0` (`max = 0.0`)**.
  - `H_integral` lifted from `5.59474e-3` -> `5.61560e-3` (`h_activation_delta_integral = +2.08538e-5`).
  - **Absolute lift quantiles (positive GPs, `n = 1,831`)**: `min = 1.99e-13`, `p50 = 5.92e-9`, `p90 = 9.53e-5`, `p95 = 4.53e-4`, `p99 = 7.47e-3`, **`max = 0.175156`**, `mean = 4.474e-4` (relative lift `p50 = 1.21e-6`, `p95 = 2.57%`, `p99 = 21.7%`, **`max = +178.2%`** at peak crack-tip Q4 GP; T3 `max = 5.43e-8`).

### Side-by-Side Fixed-Load Re-Equilibration at `u2 = 0.0088500 mm` (`0` Healing Across All Runs)

| Variant | Mode | Conv / Adm | `RF2` (kN) & `%` vs Donor | `E_el` & `%` | `E_frac` & `%` | `max_d` | Healing (`d` / `H`) | Pre/Post `POS_M` viol | `mech` (kN) / `kkt` (kN*mm) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **A: Legacy `GAP-TG-06`** | Single-pass fixed-H | `True / True` | `1.060957` (`-1.408%`) | `4.6947e-3` (`-1.393%`) | `3.7589e-4` (`+3.578%`) | `0.7265` | `0 / 0` | `1901` / `1.98` | `4.34e-15` / `2.03e-20` |
| **B: `GAP-TG-06` fixed** | Single-pass fixed-H | `True / True` | `1.060955` (`-1.409%`) | `4.6947e-3` (`-1.393%`) | `3.7590e-4` (`+3.581%`) | `0.7265` | `0 / 0` | `1831` / `1.98` | `5.44e-15` / `1.36e-20` |
| **C: Full (`GAP-TG-06` + `POS_M`)** | Single-pass fixed-H | `True / True` | `1.060472` (`-1.453%`) | `4.6926e-3` (`-1.438%`) | `3.7773e-4` (`+4.084%`) | `0.7265` | `0 / 0` | **`0`** / `1.93` | `5.33e-15` / `1.36e-20` |
| **C: Full (`GAP-TG-06` + `POS_M`)** | **Full coupled staggered** | **`False / False`** | `0.857579` (`-20.308%`) | `3.7948e-3` (`-20.295%`) | `1.0179e-3` (`+180.498%`) | `1.0000` | **`0 / 0`** | **`0` / `4.41e-13`** | `5.11e-15` / `1.85e-6` |

- **Critical Physical Finding**: Single-pass fixed-H re-equilibration stays within `-1.453%` force / `-1.438%` elastic energy, whereas **full coupled staggered re-equilibration (`H = max(H, POS_M(u_new))`)** reveals that `u2 = 0.0088500 mm` (and even `0.008600 mm`, where full staggered gave `-17.57%` / `max_d = 1.0000`) is **physically supercritical on the `2x`-finer FIX-13 crack-tip mesh** because mesh refinement reduces numerical toughness $G_c^{\text{num}}(h) = G_c(1 + h/(2l_0))$, driving spontaneous crack-tip nucleation (`d -> 1.0`) with `0` healing violations and `post_posm <= 4.4e-13`.

---

## 2. Offline-Calibrated Hold-Equilibrated Donor Packages (`Case 1 V6`, `Case 2 V3`, `Case 4 V3`)

- **Builder**: `results/validation/adaptive_increment_controller_v1/build_hold_equilibrated_donor_packages.py` (`B88116D1...`)
- **Isolated Stage-1 DC Controller Candidate**: `results/validation/adaptive_increment_controller_v1/controller_hold_eq_stage1_candidate/CANDIDATE_SUMMARY.json` (`12DEC6EC...`, `0` live edits, `0` PBS):
  - `exp_v5_g0_patch_trust_root.py` (`FDFA52C1... -> 0DAF9265...`)
  - `preflight_package49_authorization.py` (`1140ACAE... -> C0587BB1...`)
  - `.agents/scripts/Invoke-GuardedSsh.ps1` (`BE88368C... -> 2E6617AE...`)

| Chain | Offline Calibrated Hold Target (`RealStaggeredCase1Backend`) | Step-1 Schedule (`t_hold_start=0.90`, Step-1 only, `N_PHYS FREQ=1`) | Stage-1 DC Manifest (Registered in Candidate) | Offline Stage-2 SOLVE Manifest (Unregistered / Blocked) |
| --- | --- | --- | --- | --- |
| **`P0_CASE1_V6_HOLD`** | `u2 = 0.008600 mm` (`23` iters, `max_d = 0.66748`, `RF2 = 1.056165 kN`, `mech=5.33e-15`, `kkt=1.58e-8`) | `RAMP_HOLD_C1_V6` (`dt=0.002`, `50` hold incs), `PK_C1_C00_EXP5R1_DONOR_V6.inp` (`E55A5599...`) | `PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC` (`2879A91C...`, `1h`) | `PK_C1_C00_EXP5R1_DONOR_V6_EQ` (`3B81D629...`, `2h`) |
| **`P1_CASE2_V3_HOLD`** | `u2 = 0.006950 mm` (`16` iters, `max_d = 0.58602`, `RF2 = 0.711614 kN`, `mech=3.00e-15`, `kkt=6.87e-9`) | `RAMP_HOLD_C2_V3` (`dt=0.002`, `50` hold incs), `PK_C2_C00_EXP5R1_DONOR_V3.inp` (`544D1562...`) | `PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC` (`7B80C27A...`, `1h`) | `PK_C2_C00_EXP5R1_DONOR_V3_EQ` (`98434CDC...`, `2h`) |
| **`P2_CASE4_V3_HOLD`** | `u2 = 0.006520 mm` (`35` iters, `max_d = 0.50730`, `RF2 = 0.825830 kN`, `mech=3.33e-15`, `kkt=1.06e-8`; snapback by `0.006580 mm`) | `RAMP_HOLD_C4_V3` (`dt=0.001`, `100` hold incs), `PK_C4_EXP5R1_SEVENHOLE_DONOR_V3.inp` (`2D8848C2...`) | `PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC` (`40BF4BBE...`, `1h`) | `PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ` (`AD030C6E...`, `4h`) |

- **Verification**: `test_hold_eq_and_isolated_transfer_driver_v2.py` + `test_transfer_gap_tg06_posm_candidate.py`: **`12/12 PASS` (`0.126s`)**, confirming live controller/transfer/UEL non-mutation, Stage-1 DC trust-root/gate/preflight pass, fail-closed blocking of offline Stage-2 SOLVEs, Step-1-only + constant-`u2` hold + `N_PHYS FREQ=1` deck contracts, and `1429465` transfer report invariants.
