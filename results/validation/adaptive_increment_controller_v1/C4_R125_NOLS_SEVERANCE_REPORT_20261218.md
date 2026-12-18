# Method C Case 4 (Seven-Hole) Conforming NOLS Multi-Cycle Report (2026-12-18)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Model**: Gemini 4 Hydrogen (High)
- **Protocol**: `project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md` (`|RF2 hold jump| <= 5%`, `healing == 0`, `7/7 holes untouched`)
- **UEL**: `f42_mixed_uel_committed_obstacle_exp_v5_r2.for` (`3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`); frozen baseline `f42_mixed_uel.for` (`CE8D5EDC...`) untouched; Case 4 length scale `l0 = 0.0080 mm` (`slit_y = -1.0, slit_a0 = -1.0`).
- **V7C Donor Base**: `1429962.mmaster02` Step 1 Inc 733 (`u2=0.005650 mm`, `RF2=0.74828 kN`, `max_d=0.3001`, `2566` el). V7C terminal G2 (`5.958e-6`) and G6 ramp (`3.784e-5`) caveats documented as non-blocking quality notes; causal prefix 733 is strictly pre-peak.

## Cycle Summary (C01-C05 + Preserved C04 Attempt 1 + Queued C06)

| Cycle | DC PBS | SOLVE PBS | Elems (Q4+T3, ties) | u2 (mm) | Hold RF2 jump (%) | Heal (d/H) | max_d_end | RF2_end (kN) | Gate / Status |
|---|---|---|---|---|---|---|---|---|---|
| C01 | 1430000.mmaster02 | 1430001.mmaster02 | 3686 (3208+478, 0) | 0.005650 -> 0.006050 | -2.7094% | 0/0 | 0.4880 | 0.763440 | **PASS** (`HND-026`) |
| C02 | 1430002.mmaster02 | 1430003.mmaster02 | 5622 (4155+1467, 0) | 0.005850 -> 0.006200 | -1.3894% | 0/0 | 1.0000 | 0.512933 | **PASS** (Hole 4-6-7 bridge) |
| C03 | 1430007.mmaster02 | 1430008.mmaster02 | 6623 (4374+2249, 0) | 0.006100 -> 0.007100 | -1.5295% | 0/0 | 1.0000 | 0.256905 | **PASS** (right edge `x=1` severed) |
| C04-A1 | 1430015.mmaster02 | 1430016.mmaster02 | 7510 (4468+3042, 0) | 0.006900 -> 0.007900 | Exit 1 (210 it, 10 cutbacks) | - | - | - | **REJECTED_STEP1_HOLD_CONV_FAIL** (preserved) |
| C04B | 1430151.mmaster02 | 1430152.mmaster02 | 7526 (4471+3055, 0) | 0.006800 -> 0.007900 | -0.8510% | 0/0 | 1.0000 | 0.154768 | **PASS** (left `x=0..0.05` severed) |
| C05 | 1430157.mmaster02 | 1430158.mmaster02 | 8201 (4549+3652, 0) | 0.007700 -> 0.009200 | -0.3209% | 0/0 | 1.0000 | 0.075423 | **PASS** (`9.88%` peak; Hole 2->1) |
| C06 | Pending slot | Pending slot | 8201 (4549+3652, 0) | 0.009200 -> 0.012500 | offline -0.2007% | 0/0 | - | target `<0.038` | **BUILT & STAGED** (blocked by 4-job limit) |

## Physical Progression & Rollback Verification
1. **All 5 accepted cycles (C01-C05)** exited 0, had `0` hanging ties, preserved all `7/7` circular holes untouched (`min_node_r >= r - 1.5e-5`), recorded `0` damage/history healing violations, and passed the `+-5%` hold continuity gate (`-2.7094%` to `-0.3209%`).
2. **Rollback protocol verified in production**: Attempt 1 C04 (`1430016`, C03 `inc=160`, `u2=0.006900`) failed Step-1 Hold convergence due to proximity to the Hole 1-Hole 2 collapse cliff (`offline coupled_80iter = -48.77%`). Evidence was harvested and preserved (`C4_C04_ATTEMPT1_1430016_REJECTED.json`); rolling back to C03 `inc=140` (`u2=0.006800`, `coupled_80iter = -2.17%`) yielded C04B (`1430152`, Exit 0, hold `-0.8510%`).
3. **Partial severance status at C05 (`9.88%` peak)**: Right side (`Hole 4 -> Hole 6 -> Hole 7 -> x=1.0`), middle (`Hole 4 -> Hole 2`), and left outer edge (`x=0 -> Hole 1`) are completely severed (`RF2 = 0.075423 kN` vs `C01` `0.763440 kN` peak, `-90.12%` drop). Only a `~0.03 mm` ligament above Hole 1 remains intact.
4. **C06 readiness & exact queue block**: Same-mesh C06 package (`P2_case4_c06_exp5_r2_conf_u00920_entryq`, `u2: 0.009200 -> 0.012500 mm`, 330 incs, `SP -0.069%`, `10-stag -0.201%`, `80-stag -0.207%`, cf. Case 2 C08 continuation because an 8595-el RG mesh breached `-8.53% / -16.70%`) is built and staged on cluster, blocked at `Invoke-Mode1Execution.ps1 -VerifyOnly` solely by the active 4-job user limit (`1429992`, `1430043`, `1430156`, `1430160` running `PK_NORM_R*`).

## Figures
- `results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_sequence.png`
- `results/validation/adaptive_increment_controller_v1/figures/fig_c4_r125_nols_crack_meshes.png`
