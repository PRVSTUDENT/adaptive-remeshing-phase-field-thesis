# Method C Offline `G_CKPT_01..06` Snapshot Audits & Isolated Transfer-Fix Candidate (`GAP-TG-06` + `H >= POS_M`) — 2026-12-17

- **Task Scope**: Offline execution per `HND-C22R-ADAPTINC-ENTRYQ-20261217-007` (`APPROVE / CONTINUE`).
- **New PBS Submissions**: `0` (cluster `qstat -u pr21vyci` = `0`).
- **Live Code Edits**: `0` (`case3_single_job_orchestrator.py` `18491F56...`, `isoparametric_gp_transfer.py` `6B421EB1...`, frozen `f42_mixed_uel_committed_obstacle_exp_v5_r1.for` `40D3803C...` unchanged).
- **Model Used**: `Gemini 4 Neon (High)`.
- **Master Goal Status**: `OPEN`.

---

## 1. Native `G_CKPT_01..06` Six-Gate Snapshot Audits

Audit driver: unmodified `results/validation/cross_benchmark_resolution_v2/audit_p0_c1_donor_v4_six_gates.py`.
Full audit JSONs:
- `results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429465_C1_V5.json` (`FC6CFEFF...`)
- `results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429462_C2_V2_STEP1.json` (`0D00BDCA...`)
- `results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429463_C4_V2_STEP1.json` (`8BB60347...`)
- Consolidated JSON: `results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_AND_TRANSFER_FIX_CANDIDATE_20261217.json` (`EC730666...`)

### Gate-by-Gate Summary Table

| Gate | `1429465.mmaster02` (`Case 1 V5`, `Step 1 Inc 456`, `u2=0.008850 mm`) | `1429462.mmaster02` (`Case 2 V2`, `Step 1 Inc 20`, `u2=0.005000 mm`) | `1429463.mmaster02` (`Case 4 V2`, `Step 1 Inc 20`, `u2=0.005000 mm`) |
| --- | --- | --- | --- |
| **Overall Disposition** | **FAIL** (`overall_pass=false`) | **FAIL** (`overall_pass=false`) | **FAIL** (`overall_pass=false`) |
| **Checkpoint** | `Step 1 Inc 456`, `t=0.9015`, `RF2=1.0761224 kN`, `2988` nodes, `11,360` HPs (`264` T3 slots) | `Step 1 Inc 20`, `t=1.0000`, `RF2=0.54831437 kN`, `3010` nodes, `11,402` HPs (`222` T3 slots) | `Step 1 Inc 20`, `t=1.0000`, `RF2=0.6821384 kN`, `2688` nodes, `9,961` HPs (`303` T3 slots) |
| **`G_CKPT_01`** (Mech. Equil., tol `1e-7 kN`) | **FAIL**: `max_free = 3.6921e-4 kN`, `global_rf2 = -8.1304e-6 kN`, `top_vs_rp = 1.0139e-5 kN` (`U1/U2` from ODB float32; see note) | **FAIL**: `max_free = 8.3383e-4 kN`, `global_rf2 = -4.3651e-4 kN`, `top_vs_rp = 1.4528e-3 kN` | **FAIL**: `max_free = 5.2271e-4 kN`, `global_rf2 = -1.6912e-5 kN`, `top_vs_rp = 7.4833e-4 kN` |
| **`G_CKPT_02`** (Phase KKT, tol `1e-6 kN*mm`) | **FAIL**: `max_kkt = 1.1288e-6 kN*mm` (`0` active-set sign violations) | **FAIL**: `max_kkt = 2.1457e-6 kN*mm` (`0` active-set sign violations) | **FAIL**: `max_kkt = 1.1375e-6 kN*mm` (`0` active-set sign violations) |
| **`G_CKPT_03`** (Irrev. & Bounds) | **FAIL** (`0` DAT/ODB healing violations, `456/456` STA=MSG, `0` DAT errors; failed due to ODB `457` frames vs `456` STA + missing DAT `U3` at `Inc 456`) | **FAIL** (`0` DAT/ODB healing violations, `24/24` STA=MSG, `0` DAT errors; failed due to ODB `25` frames vs `24` STA + missing DAT `[2,4]` on abort) | **FAIL** (`0` DAT/ODB healing violations, `81/81` STA=MSG, `0` DAT errors; failed due to ODB `82` frames vs `81` STA + missing DAT `[2,61]` on abort) |
| **`G_CKPT_04`** (64-bit Snapshot / IMIX8 / ODB Parity) | **FAIL** (`imix8`, receipt, obstacle digests, `264` zero T3 slots, and `11,360` ODB `SDV2` parity `2.259e-8` ALL PASS; failed ONLY because DAT `N_PHYS` `FREQUENCY=5` omitted `U3` at `Inc 456`) | **PASS** (`imix8`, receipt, obstacle digests, `max_dn_c_vs_dat_u3 = 4.707e-9`, `222` zero T3 slots, `11,402` ODB `SDV2` diff `7.261e-9`) | **PASS** (`imix8`, receipt, obstacle digests, `max_dn_c_vs_dat_u3 = 4.877e-9`, `303` zero T3 slots, `9,961` ODB `SDV2` diff `1.847e-9`) |
| **`G_CKPT_05`** (Causal Damage `d >= 0.50`) | **PASS**: `max_dn_c = 0.726540`, `min_dn_c = -5.64e-15`, `x_tip_05 = 0.504068 mm` | **FAIL**: `max_dn_c = 0.205478 < 0.50`, `x_tip_05 = null` | **FAIL**: `max_dn_c = 0.158833 < 0.50`, `x_tip_05 = null` (Note: `Step 2 Inc 61` `.dat` later reached `0.545936`) |
| **`G_CKPT_06`** (Energy Balance, tol `1e-7 kN*mm`) | **FAIL**: `456/456` STA rows, `hold_u2_constant=true` (`1.33e-10 mm`, `3` hold incs), `ramp_inc = 1.038e-6`, `ramp_cum = 6.628e-7`, `hold_inc = 4.135e-7`, `hold_cum = 3.981e-7` | **FAIL**: `24/24` STA rows, `hold_u2_constant=false` (`2.50e-4 mm`, no Step-1 hold plateau), `ramp_inc = 1.501e-7`, `ramp_cum = 8.904e-7`, `step2_inc = 6.168e-6` | **FAIL**: `81/81` STA rows, `hold_u2_constant=false` (`2.50e-4 mm`, no Step-1 hold plateau), `ramp_inc = 2.494e-7`, `ramp_cum = 1.449e-6`, `step2_inc = 9.617e-6` |

### Key Diagnostic Findings from the Audits
1. **None of the three snapshots qualifies as a `G_CKPT_01..06` PASS donor yet**, and all three failures have transparent, physically consistent mechanisms:
   - **`1429465` (`Case 1 V5`)**: Reached `u2 = 0.0088500 mm` with `max d = 0.726540` (`G_CKPT_05 PASS`), exact 64-bit cryptographic/ODB snapshot parity (`2.259e-8`), and zero healing violations across all `456` accepted increments — but Abaqus diverged at `Inc 457` after only `3` hold increments, leaving staggered `G_CKPT_01` (`3.69e-4 kN`) and `G_CKPT_02` (`1.13e-6 kN*mm`, just `1.13x` above `1e-6`) not yet relaxed and leaving `.dat` `N_PHYS` (`FREQUENCY=5`) absent at non-multiple-of-5 `Inc 456`. Native `audit_donor_solve` raised `KeyError(1)` at `(1, 456)`; `U1/U2` for `(1, 456)` were supplied from `odb_extract.json.gz` (32-bit float) while `dat_u3` was kept honestly `NaN` (no spoofing).
   - **`1429462` (`Case 2 V2`) & `1429463` (`Case 4 V2`)**: Both PASSED `G_CKPT_04` natively (`4.7e-9`–`4.9e-9` `dn_c` vs `.dat U3`, `1.8e-9`–`7.3e-9` ODB `SDV2` parity, zero T3 storage slots, zero healing violations). Both FAILED `G_CKPT_01`/`02`/`06` because Step 1 (`0 -> 0.005 mm` in 20 ramp increments) lacked a constant-`u2` hold plateau to relax staggered `(u, d)` lag (`max_hold_u2_dev = 2.50e-4 mm`), and FAILED `G_CKPT_05` because `u2 = 0.005 mm` is still below the `d >= 0.50` trigger (`max d = 0.2055` and `0.1588`).
   - **Common `G_CKPT_03` ODB Frame Count Pattern**: All three jobs exited `Exit_status=1` on an unconverged attempt (`1,457`, `2,5`, `2,62`), leaving `odb_accepted_frames = sta_accepted_count + 1` while recording **zero healing violations** in both DAT and ODB channels.

---

## 2. Isolated Transfer-Fix Candidate (`GAP-TG-06` + `H := max(H_transferred, POS_M_receiver)`)

- **Candidate Module**: `results/validation/adaptive_increment_controller_v1/transfer_gap_tg06_posm_candidate.py` (`A2E5B9498D51406BEDDCC0BCFFB960EFDD15D521A581EB881C3D78BE45330A99`)
- **Regression Suite**: `results/validation/adaptive_increment_controller_v1/tests/test_transfer_gap_tg06_posm_candidate.py` (`3D276729E0E7041C31D81B7F653443F966E61220BC47A76EDE2595237E3A8B28`)

### Scope & Corrections Implemented
1. **`GAP-TG-06` Attenuation & Averaging Fixes**:
   - **Strict 1-GP triangle read**: reads `(host_eid, 1)` (with optional `(host_eid, 0)` compatibility) without any `/3` divisor, eliminating the `3x` history attenuation defect on triangular donor elements.
   - **Bilinear isoparametric reconstruction for quad->tri and quad->quad**: replaces unweighted 4-GP quad averaging on triangular receivers with exact inverse-isoparametric `(xi, eta)` mapping + `M_k(xi, eta)` + `convex_clamp`.
   - **Unclipped same-flank fallback**: removes premature bounding-box skipping in fallback host resolution while preserving strict `FIX-13` slit-flank separation (`cross_flank_violations == 0`).
   - **Fail-closed integrity**: raises `KeyError`/`ValueError` on missing, non-finite, negative, or unresolved host donor keys rather than substituting `0.0`.
2. **Thermodynamic Consistency Projection (`H := max(H_transferred, POS_M_receiver)`) & Energy Accounting**:
   - Evaluates exact plane-strain `POS_M(eps)` for both 4-GP `Q4` and 1-GP `T3` receiver elements matching `f42_mixed_uel_committed_obstacle_exp_v5_r1.for` (`C12_0`, `C33_0`, `E_POS = max(0, e11 + e22)`).
   - Projects `H_consistent(gp) := max(H_transferred(gp), POS_M_receiver(gp))` pointwise.
   - Reports explicit domain-integrated accounting: `domain_area`, `elastic_energy_degraded`, `elastic_energy_undamaged`, `fracture_energy_at2`, `total_internal_energy`, `h_integral_transferred`, `h_integral_posm_floor`, `h_integral_consistent`, `h_activation_delta_integral`, `degraded_history_work_before/after`, `effective_driving_total_before/after`, `num_gps_activated_by_posm`, `max_h_raise`, and `pos_m_inconsistency_before/after_max`.

### Verification Results
- `test_transfer_gap_tg06_posm_candidate.py`: **8/8 PASS** (`0.003s`) covering:
  - `T1`: Tri -> Quad exact `H0` (`12.0`, rejecting `4.0 = 12/3`);
  - `T2`: Quad -> Tri exact linear gradient (`16.80`, rejecting quad mean `15.0`);
  - `T3`: Tri -> Tri identity (shortcut + bypass + `(eid, 0)`);
  - `T4`: `FIX-13` slit-flank isolation (`1.0` vs `99.0`, `0` cross-flank violations);
  - `T5`: Fail-closed missing/negative/far-outside keys + unclipped boundary fallback (`c_dist = 0.002 <= 0.05`);
  - `T6`: Exact Q4 & T3 `POS_M` verification in uniaxial tension, volumetric compression (`E_POS = 0`), and simple shear;
  - `T7`: `H := max(H_tr, POS_M)` lift + invariance + exact Q4/T3 elastic and AT2 fracture energy accounting;
  - `T8`: Non-mutation guard confirming `f42_mixed_uel_committed_obstacle_exp_v5_r1.for` (`40D3803C...`) and live transfer targets untouched.
