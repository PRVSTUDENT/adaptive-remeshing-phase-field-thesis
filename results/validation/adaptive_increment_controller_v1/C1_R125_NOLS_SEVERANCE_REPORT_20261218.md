# Method C Case 1 R125 NOLS Multi-Cycle Severance Report (2026-12-18)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Model**: Gemini 4 Hydrogen (High)
- **Protocol**: `project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md` (`|RF2 hold jump| <= 5%`, `healing == 0`)
- **UEL**: `f42_mixed_uel_committed_obstacle_exp_v5_r2.for` (`3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`); frozen baseline `f42_mixed_uel.for` (`CE8D5EDC...`) untouched.
- **Donor base**: `1429623.mmaster02` Step 1 Inc 288 (`u2=0.006934 mm`, `RF2=0.89275 kN`, `max_d=0.374812`, `2906` el).

## Cycle Summary (C01-C08)

| Cycle | DC PBS | SOLVE PBS | Elems (Q4+T3, ties) | u2 (mm) | Hold RF2 jump (%) | Heal (d/H) | max_d_end | Tip (x, y) mm | RF2_end (kN) | Gate |
|---|---|---|---|---|---|---|---|---|---|---|
| C01 | 1429966.mmaster02 | 1429967.mmaster02 | 2953 (2797+156, 0) | 0.006934 -> 0.007234 | -0.2320% | 0/0 | 0.4423 | (0.5000, 0.5000) | 0.925040 | PASS |
| C02 | 1429972.mmaster02 | 1429973.mmaster02 | 3085 (2797+288, 0) | 0.007234 -> 0.007534 | -0.2057% | 0/0 | 0.4921 | (0.5000, 0.5000) | 0.954789 | PASS |
| C03 | 1429974.mmaster02 | 1429975.mmaster02 | 3431 (2797+634, 0) | 0.007534 -> 0.007834 | -0.0495% | 0/0 | 0.5479 | (0.5000, 0.5000) | 0.984465 | PASS |
| C04 | 1429986.mmaster02 | 1429987.mmaster02 | 4121 (2797+1324, 0) | 0.007834 -> 0.008134 | -0.0411% | 0/0 | 0.6253 | (0.5000, 0.5000) | 1.012143 | PASS |
| C05 | 1429988.mmaster02 | 1429989.mmaster02 | 4929 (2797+2132, 0) | 0.008134 -> 0.008434 | -0.0624% | 0/0 | 0.7815 | (0.5199, 0.4978) | 1.032959 | PASS |
| C06 | 1429994.mmaster02 | 1429995.mmaster02 | 6735 (2797+3938, 0) | 0.008434 -> 0.008734 | -0.4562% | 0/0 | 1.0000 | (0.6086, 0.5019) | 0.871036 | PASS |
| C07 | 1429996.mmaster02 | 1429997.mmaster02 | 6780 (2778+4002, 0) | 0.008734 -> 0.009134 | -1.3927% | 0/0 | 1.0000 | (0.7340, 0.4989) | 0.655295 | PASS |
| C08 | 1429998.mmaster02 | 1429999.mmaster02 | 6897 (2727+4170, 0) | 0.009134 -> 0.009734 | -4.0777% | 0/0 | 1.0000 | (1.0000, 0.5000) | 0.012030 | PASS |

## Severance Verification
- Peak terminal cycle RF2 (C05): `1.032959 kN` (`1429623` unremeshed donor peak `1.0578 kN`).
- Terminal C08 (`1429999.mmaster02`) RF2: `0.012030 kN` (**1.16%** of C05 peak, `< 5%` threshold satisfied; `-98.84%` load drop).
- Terminal crack tip (`d >= 0.5` max x): `(1.0000, 0.5000) mm` across full ligament (`x = 0.50 -> 1.00 mm`, `1416` nodes `d >= 0.5`).
- All 8 cycles (`C01-C08`) exited 0 (`THE ANALYSIS HAS COMPLETED SUCCESSFULLY`), had `0` hanging ties, `0` healing violations, and passed the `+-5%` hold continuity gate (`-0.232%` to `-4.078%`).

## Figures
- `results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_sequence.png`
- `results/validation/adaptive_increment_controller_v1/figures/fig_c1_r125_nols_crack_meshes.png`
