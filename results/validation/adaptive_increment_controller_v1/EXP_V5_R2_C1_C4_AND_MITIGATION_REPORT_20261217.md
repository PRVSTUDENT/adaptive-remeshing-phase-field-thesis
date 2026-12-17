# Method C — `EXP_V5_R2` Case 1 V7 (`1429623`) & Case 4 Seven-Hole V4 (`1429624`) Execution, `G_CKPT_01..06` Audits & Offline Hole Snap-Back / Mitigation (`2026-12-17`)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Prior Review**: `HND-C22R-ADAPTINC-ENTRYQ-20261217-016` (`APPROVE / CONTINUE`)
- **Model Used**: `Gemini 4 Hydrogen (High)`
- **Cluster State**: `0` active/queued PBS jobs; `0` retries.
- **Frozen UEL Preserved**: `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
- **Figure**: [`fig_exp_v5_r2_c1_c4_trajectories_and_damage.png`](figures/fig_exp_v5_r2_c1_c4_trajectories_and_damage.png) (`2D4BAF93B7F34B8ED2ED14F607B84DDE01BA43E9DC17F9F3B2AC0C173504C759`)

---

## 1. Execution Chain Summary (`shortq`, `EXP_V5_R2` `3DCE168B...`)

| Case | Stage | Job Name | PBS Job ID | Node | Wall / CPUT | Exit | Cutbacks | Outcome |
| --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| Case 1 V7 | Stage-1 DC | `PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC` | `1429620.mmaster02` | `mnode004/6` | `22s` | `0` | `0` | Sealed `p0_c1_v7_r2_eq_stage1_terminal_receipt.json` (`84BDA873...`) |
| Case 4 V4 | Stage-1 DC | `PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC` | `1429621.mmaster02` | `mnode004/6` | `19s` | `0` | `0` | Sealed `p2_c4_v4_r2_eq_stage1_terminal_receipt.json` (`BF5F65BE...`) |
| Case 1 V7 | Stage-2 SOLVE | `PK_C1_C00_EXP5R2_DONOR_V7_EQ` | `1429623.mmaster02` | `mnode004/6` | `07:49` / `07:04` | `0` | `0` | **500/500 incs** (`t=1.0`, `u2=0.00860 mm`, `RF2=1.056038 kN`, `0` LS evals) |
| Case 4 V4 | Stage-2 SOLVE | `PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ` | `1429624.mmaster02` | `mnode007/5` | `14:40` / `13:34` | `0` | `0` | **1000/1000 incs** (`t=1.0`, `u2=0.00652 mm`, `RF2=0.557141 kN`, peak at inc `852`, `u2=0.006416 mm`, `0.807447 kN`) |

Across all three benchmark geometries (Case 2 `1429595`, Case 1 `1429623`, Case 4 Seven-Hole `1429624`), `EXP_V5_R2` ($C^1$ Regime-B `EPS_REG=1.0D-7`) eliminated the `RHO_L=1e8` period-2 chatter (`0` cutbacks, `100%` `Exit_status=0` completion).

---

## 2. Unmodified Native `G_CKPT_01..06` Audits

| Gate | Case 1 V7 (`1429623`, `AE847123...`) | Case 4 Seven-Hole V4 (`1429624`, `D622F4B2...`) |
| --- | --- | --- |
| Checkpoint | `PASS` (`Inc 500`, `u2=0.00860`, `RF2=1.0560382 kN`) | `PASS` (`Inc 1000`, `u2=0.00652`, `RF2=0.55714084 kN`) |
| `G_CKPT_01` (Mech Eq `<=1e-7`) | **`FAIL`** (`max_free = 3.0625e-07 kN`, `rf2_sum = 3.286e-08 kN`) | **`FAIL`** (`max_free = 1.3330e-06 kN`, `rf2_sum = 4.975e-08 kN`) |
| `G_CKPT_02` (Phase KKT `<=1e-6`) | **`PASS`** (`5.644e-10 kN*mm`, `794` active_l, `0.0` sign viol) | **`FAIL`** (`5.962e-06 kN*mm`, `1812` active_l, `1` active_u, `0.0` sign viol) |
| `G_CKPT_03` (Irrev & Bounds) | **`PASS`** (`sta=500`, `odb=500`, `0` DAT/ODB healing viols) | **`PASS`** (`sta=1000`, `odb=1000`, `0` DAT/ODB healing viols) |
| `G_CKPT_04` (64-bit Snapshot) | **`PASS`** (`dat_u3=4.911e-9`, `odb_sdv2=1.227e-8`, `11360` GPs, `264` zero T3 slots) | **`PASS`** (`dat_u3=4.976e-9`, `odb_sdv2=7.743e-7`, `9961` GPs, `303` zero T3 slots) |
| `G_CKPT_05` (Causal Damage) | **`PASS`** (`max_d=0.666157`, `x_tip=0.50 mm`) | **`PASS`** (`max_d=1.0000`, `x_tip=0.774124 mm` — post-peak fracture) |
| `G_CKPT_06` (Work-Energy) | **`FAIL`** (`hold_u2_const=2.92e-10 mm`, `last dE_el=8.00e-10`, `ramp=1.010e-6`, `hold=1.166e-6`) | **`FAIL`** (`hold_u2_const=1.79e-10 mm`, `last dE_el=3.90e-9`, `ramp=1.057e-6`, `hold=4.127e-5`) |
| **Overall Unmodified** | **`FAIL`** (`4/6` PASS; `G1` `3.06e-7` & staggered `G6`) | **`FAIL`** (`3/6` PASS; `u2_hold=0.00652 > u2_peak=0.006416 mm` post-peak) |

**Key Case 4 finding**: `PK_C4_EXP5R2_SEVENHOLE_DONOR_V4` reached peak load `RF2 = 0.807447 kN` at `Inc 852` (`u2 = 0.006416 mm`), so `u2_hold = 0.006520 mm` lies on the rapid post-peak softening branch (`RF2 = 0.557141 kN`, `max_d = 1.0`, `x_tip = 0.774 mm`). Any future pre-peak Case 4 hold donor must target `u2 < 0.006416 mm` (e.g. `~0.00630–0.00638 mm`).

---

## 3. Offline Hole Arc Snap-Back & Supercritical Mitigation (`isolated_hole_snapback_and_mitigation.py`)

- **Circular-hole arc snap-back (`0` live edits, `0` PBS)**:
  - Case 2 (`1429595` donor): auto-detected hole `(0.65, 0.65)`, `r = 0.10 mm` (`max_fit_err = 3.44e-8 mm`), snapped `14` rim midpoint nodes with `0` Jacobian rejections (`min_q4_jac = 2.18e-6`, `min_t3_area = 1.65e-5`, `min_r = 0.09999997 mm >= fit_r - 1e-6`, `hole_interior_untouched = true`).
  - Case 4 Seven-Hole: auto-detected all `7/7` holes (`max_fit_err <= 3.24e-8 mm`), snapped `157` rim nodes with `0` Jacobian rejections (`min_q4_jac = 8.90e-6`, `min_t3_area = 2.91e-5`, `hole_interior_untouched = true` on `7/7` holes).
- **Mitigation Option A (footprint sweep at `1429595`, `u2 = 0.00695 mm`, `max_d = 0.5855`)**:
  - Narrowing marked parents from `87` (`coupled FAIL 80 iters, RF2 -20.95%, max_d=1.0`) to `11` (`51 iters, RF2 -11.17%, max_d=1.0`) or `5` (`60 iters, RF2 -9.87%, max_d=1.0`) restores coupled convergence, **but does not prevent supercritical crack growth** because halving tip `h` lowers discrete toughness $G_c(1 + h/(2l_0))$ at `u2 = 0.00695 mm`.
- **Mitigation Option B (earlier remesh load sweep on Case 2 offline `RealStaggeredCase1Backend`)**:
  - `u2 = 0.00610–0.00695 mm` (`donor max_d = 0.395–0.586`): coupled `FAIL (80 iters, max_d -> 1.0)`.
  - **`u2 = 0.00550 mm` (`donor max_d = 0.3058`, `39` marked)**: coupled **converged in `14` iters**, **`RF2 = -1.616%`**, **`E_el = -1.616%`**, **`max_d = 0.6026 < 0.70`**, `0` `d/H` healing viols (`E_fr = +26.68%` due to small baseline `5.47e-5 kN*mm`). Note: `u2 = 0.00550 mm` has `donor max_d = 0.3058 < 0.50` (below the `max_d >= 0.50` damage-envelope branch, i.e., native MISESERI / earlier-remesh regime).

## 4. Verification Summary

- `pytest -v test_hole_snapback_and_mitigation.py test_exp_v5_r2_c1_c4_and_1429595_transfer.py test_exp_v5_r2_candidate.py -k "not roundtrip"`: **`8 passed, 2 deselected in 3.71s`** (`2` roundtrip tests deselected because live controller files reflect the authorized post-`HND-016` Stage-1/Stage-2 deployments).
