# Case 2 V4 (`EXP_V5_R2` `C^1` Regime-B) Execution & Native `G_CKPT_01..06` Audit (`1429595.mmaster02`)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Prior Review**: `HND-C22R-ADAPTINC-ENTRYQ-20261217-014` (`APPROVE / CONTINUE`)
- **Model Used**: `Gemini 4 Hydrogen (High)`
- **Cluster State**: `0` active/queued PBS jobs; `0` retries.

## 1. Execution Chain Summary (`shortq`)

| Stage | Job ID | PBS Job | Node | Queue | Walltime / CPUT | Exit | Key Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Stage-1 DC | `PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC` | `1429594.mmaster02` | `mnode004/6` | `shortq` | `00:00:35` / `00:00:22` | `0` | Sealed `p1_c2_v4_r2_eq_stage1_terminal_receipt.json` (`39CE7E1C...`) |
| Stage-2 SOLVE | `PK_C2_C00_EXP5R2_DONOR_V4_EQ` | `1429595.mmaster02` | `mnode004/6` | `shortq` | `00:07:19` / `00:06:31` | `0` | **500/500 incs completed (`t=1.000`, `0` cutbacks)**; snapshot `8612C668...` (`410504 B`) |

Relative to `EXP_V5_R1` baselines (`1429500` `LINE SEARCH=4` aborted at `Inc 456`; `1429588` `NOLS` aborted at `Inc 102`), replacing only Regime (B) in `IENFORCE` with the $C^1$ quadratic-linear transition (`EPS_REG=1.0D-7`) completely eliminated period-2 chatter (`0` additional line-search residual/operator evaluations in `.msg` tail; `1–8` equilibrium iterations per increment through `Inc 500`).

## 2. Unmodified Native `G_CKPT_01..06` Audit (`G_CKPT_AUDIT_1429595_C2_V4_R2_HOLD.json` `77DE36A0...`)

- **Checkpoint Identity**: `PASS` (`Step 1, Inc 500, t = 1.000000, u2 = 0.006950 mm, rf2 = 0.71156698 kN`).
- **`G_CKPT_01` (Equilibrium)**: **`PASS`** — `max_abs_free_dof_residual_kN = 5.4342e-08` (`<= 1e-7`), `global_rf2_sum_kN = -7.3510e-08` (`<= 1e-7`).
- **`G_CKPT_02` (Phase KKT)**: **`PASS`** — `max_phase_kkt_residual_kNmm = 4.5879e-11` (`<= 1e-6`), `active_lower_nodes = 668`, `worst_lower_active_sign_violation_kNmm = 0.0`.
- **`G_CKPT_03` (100% Irreversibility & Bounds)**: **`PASS`** — `sta = 500`, `odb = 500`, **`dat_u3_healing_violations = 0`**, **`odb_sdv2_healing_violations = 0`**.
- **`G_CKPT_04` (64-bit Snapshot Provenance)**: **`PASS`** — `max_dn_c_vs_dat_u3_diff = 4.935e-09`, `odb_sdv2_max_abs_diff = 2.526e-08` (`11,402` GPs, `222` zero T3 storage slots).
- **`G_CKPT_05` (Causal Damage)**: **`PASS`** — `max_dn_c = 0.585488` (`>= 0.50`), `x_tip_d_ge_05_mm = 0.50 mm`.
- **`G_CKPT_06` (Incremental Work-Energy Accounting)**: **`FAIL`** (strict unmodified audit) — `hold_u2_constant_pass = true` (`1.647e-10 mm`), `hold_last_inc_abs_dE_el_kNmm = 1.000e-10`, `hold_last_inc_abs_dE_frac_kNmm = 5.000e-11`, all `50` hold increments equilibrated cleanly; however `2/500` staggered transition increments exceeded `1.0e-7 kN*mm`:
  - `inc = 102` (`t=0.204`, right after `20x` ramp knee): `dW - dE_tot = +1.181e-06 kN*mm` (`dE_el=+1.568e-06`, `dE_fr=+2.797e-07`), while remaining `449` ramp increments are `<= 8.057e-08`.
  - `inc = 452` (`t=0.904`, second constant-`u2` hold increment): `dW - dE_tot = +3.754e-07 kN*mm` (`du2=0`, `dE_el=-5.793e-07`, `dE_fr=+2.039e-07`), decaying monotonically (`454: 7.706e-08 -> 456: 4.049e-08 -> 458: 2.532e-08 -> 500: ~1e-10`).
  - Note: Both `inc 102` and `inc 452` match the exact one-pass staggered release signature observed earlier in `1429465` (`ramp=1.038e-6`, `hold=4.135e-7`) rather than an `EXP_V5_R2` obstacle solver defect.
- **Overall Unmodified Disposition**: **`FAIL`** strictly because `G_CKPT_06` is `FAIL` (`5/6` gates `PASS`: `G_CKPT_01..05 = PASS`).
