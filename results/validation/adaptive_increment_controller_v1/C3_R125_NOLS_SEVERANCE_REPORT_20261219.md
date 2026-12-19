# Method C Case 3 (Three-Hole Plate) Conforming NOLS Multi-Cycle Severance Report (2026-12-19)

- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Models used**: `DeepSeek V4.1 Flash (latest)` (donor, C01–C06L, C07-A1); `AGY` / `Gemini Helium (High)` (C07-A1 root-cause diagnosis, C07C technical failure record, C07D severance run, figures, report, and closeout)
- **Protocol**: `project_coordination/PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217.md` (`|RF2 hold jump| <= 5%`, `healing == 0`, `3/3 holes untouched`, severance `|RF2| < 0.21159555 kN` = `5%` of Case 3 benchmark peak `4.231911 kN`)
- **UEL**: `f42_mixed_uel_committed_obstacle_exp_v5_r2.for` (`3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`); frozen baseline `f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`) untouched.
- **Physics & Geometry**: Pandey & Kumar (2025) Sec. 4.3 three-hole notched plate (`65 x 120 mm`, notch `x=0..10 mm` at `y=70 mm`, slot thickness `0.4 mm`, pin holes `r=5 mm` at `(20, 100)` and `(20, 20)`, central hole `r=10 mm` at `(36.5, 51)`), `E = 210 GPa`, `nu = 0.30`, `Gc = 0.00228 kN/mm`, `l0 = 0.285 mm`, `k = 1e-7`.
- **Donor**: `1430168.mmaster02` DC (Exit 0, `37s`) -> `1430172.mmaster02` SOLVE (Exit 0, `00:21:15`, `4,671` el: `4,542` Q4 + `129` T3, `4,812` nodes); causal prefix Step-1 Inc 589 (`t=0.5890`, `u2=0.044734943 mm`, `RF2=3.542386 kN`, `max_d=0.350136`), approved under `HND-C22R-ADAPTINC-C3DON-20261218-029`.

## 1. Accepted Cycle Summary (C01–C07D; All Gate PASS, `0` Ties, `0/0` Healing, `3/3` Holes Untouched)

| Cycle | DC PBS | SOLVE PBS | Elems (Q4+T3) | u2 start -> end (mm) | Hold RF2 jump (%) | Heal (d/H) | max_d end | RF2 end (kN) | % bench peak | Walltime | Gate / Role |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| C00 Donor | 1430168 | 1430172 | 4,671 (4542+129) | 0 -> 0.044735 (Inc 589) | — | — | 0.3501 | 3.542386 | 83.71% | 00:21:15 | **PASS** (causal prefix) |
| C01 | 1430203 | 1430204 | 6,006 (5314+692) | 0.044735 -> 0.045735 | -0.6220% | 0/0 | 0.3881 | 3.595848 | 84.97% | 00:06:48 | **PASS** |
| C02 | 1430206 | 1430207 | 8,570 (6777+1793) | 0.045735 -> 0.047235 | -0.1868% | 0/0 | 0.4306 | 3.700822 | 87.45% | 00:10:54 | **PASS** |
| C03 | 1430216 | 1430219 | 11,151 (7313+3838) | 0.047235 -> 0.049235 | -0.0595% | 0/0 | 0.5136 | 3.844130 | 90.84% | 00:13:38 | **PASS** |
| C04 | 1430220 | 1430221 | 13,524 (7384+6140) | 0.049235 -> 0.052235 | -0.0530% | 0/0 | 1.0000 | 3.966531 | 93.73% | 00:23:59 | **PASS** (fork anchor) |
| C05* | 1430222 | 1430224 | 17,288 (8260+9028) | 0.052235 -> 0.054735 | -0.7467% | 0/0 | 1.0000 | 3.910363 | 92.40% | 00:22:05 | **PASS** (pre-fork) |
| C06L | 1430239 | 1430240 | 17,288 (8260+9028) | 0.052235 -> 0.300000 | -0.7467% | 0/0 | 1.0000 | 0.871142 | 20.59% | 01:32:26 | **PASS** (hole breach) |
| **C07D** | **1430276** | **1430277** | **20,833 (9153+11680)** | **0.300000 -> 0.450000** | **-1.4485%** | **0/0** | **1.0000** | **0.138635** | **3.28%** | **00:38:10** | **PASS (SEVERED)** |

*`C05` passed all gates; because `C06A–E` launched from `C05` hit the iter-25 Step-1 divergence abort under default `I_0=20/I_R=20`, `C06L` forked cleanly from the proven `C04` terminal donor using the identical `17,288`-element mesh and hold.*

## 2. Preserved Failed / Rejected Attempts (Zero Deletions)

| Cycle | Label | DC PBS | SOLVE PBS | Elems | Exit / Walltime | Root Cause & Disposition |
|---|---|---|---|---|---|---|
| C06 | C06A–E (5 attempts) | 1430225/229/231/235/237 | 1430226/230/232/236/238 | 17,288–22,097 | Exit 1 (`00:06:19`–`00:08:50`) | Step-1 Hold aborted at iter 25 in all 10 attempts (`I_0=20/I_R=20`). Preserved (`C3_C06_ATTEMPT1_1430226_REJECTED.json`, `C3_C06_RETRY_LINEAGE_REJECTED.json`); offline exact `IENFORCE` Newton on C06D later converged at iter 30 (`max|R|=8.39e-7`). |
| C07 | C07-A1 | 1430257 | 1430262 | 29,695 | Exit 1 (`00:10:58`) | Two defects isolated (`C3_C07_ATTEMPT1_1430262_REJECTED.json`): (1) `I_0=20/I_R=20` aborted converging `IENFORCE` active-set wave at iter 25 (exact offline Newton converged at **iter 32**, `max|R|=4.09e-7`); (2) 2,670-el halo marking gave `-17.86%` offline single-pass RF2 jump. |
| C07 | C07C | 1430274 | 1430275 | 20,833 | Exit 1 (`00:00:20`) | Pre-solver `IAUTH_SCAN` `code=69 / IERR=2` (0 increments): 66-char `operation` exceeded Fortran `CHARACTER*64` buffer (`C3_C07C_1430275_TECH_FAIL_AUTH64.json`). Fixed with `<=54`-char `campaign_id` assert in `build_c3_cycle_package.py`. |

Note: `C07B` (`22,634` el, 0 PBS) was screened offline only and superseded by `C07C/C07D` after a 10-inc offline hold trace isolated `-8.84%` pin-hole Dirichlet BC refinement relaxation vs `-1.31%` same-mesh.

## 3. Physical Progression & C07D Root-Cause Resolution Verification

1. **Main crack to central hole (`C06L`, `1430240`)**: The curved notch crack breached the central hole rim at Step-2 Inc 160 (`min_dist_central = 0.000 mm` at `(31.14, 59.44)`, rim `max_d = 0.9998` at `(32.24, 60.05)`), plateauing near `RF2 = 0.86–0.87 kN` through `u2 = 0.300 mm` while the central-hole right rim `(46.50, 50.69)` rose to `d = 0.3501`. Note that the observed `C06L` peak force reached `5.363 kN` at `u2 = 0.0853 mm` (higher than the `4.231911 kN` reference benchmark peak; both are reported honestly).
2. **Causal, corridor-free refinement (`C07D`, `1430277`)**: Marked `576` elements using purely causal `ZZ top 5% (d_elem < 0.45, A > 0.005)` plus a coordinate-free `10`-ring topological Dirichlet-BC collar guard (`491` elements on the central-hole right rim, `0` hardcoded coordinates/corridors). Receiver: `20,833` conforming Q4+T3 elements (`9,153` Q4 + `11,680` T3, `15,443` nodes, `0` hanging ties, `3/3` holes untouched). Offline exact-BC continuity improved to `single_pass = -0.060%` and `staggered_10inc = -1.075%` (`0` healing).
3. **Iteration-window fix verified live**: With Step-1 `*CONTROLS, PARAMETERS=TIME INCREMENTATION = 60,60,70,80,75,4,100,10` (identical convergence tolerances and unchanged UEL `3DCE168B`), `1430277` cleared Step-1 Hold Inc-1 on **Attempt 1 in 27 iterations** (`0` cutbacks across all `160/160` increments, `00:38:10` walltime, `00:37:50` CPU, `6,038,672 KB` peak mem).
4. **Full severance achieved (`C07D`, `1430277`)**:
   - Hold continuity: `Inc 1 RF2 = -0.5283%`, `Hold-end RF2 = -1.4485%` (`E_el -1.3095%`, `E_fr +0.2245%`), `0/0` healing (`min_dd = -1.86e-9`, `min_dh = 0.0`), `3/3` holes untouched -> **gate PASS**.
   - Right-ligament re-nucleation & propagation: right rim crossed `d >= 0.50` at Step-2 Inc 30 (`u2 = 0.330 mm`, secondary peak `RF2 = 0.8911 kN`, `max_x = 46.77 mm`), reached `d = 1.0` by Inc 50 (`u2 = 0.350 mm`), crossed the predeclared `5%` benchmark peak severance threshold (`0.2116 kN`) at Inc 110 (`u2 = 0.410 mm`, `RF2 = 0.2070 kN = 4.89%`), and ended at Inc 150 (`u2 = 0.450 mm`) with **`RF2 = 0.138635 kN` (`3.276%` of benchmark peak `-96.72%`; `2.585%` of observed C06L peak `-97.42%`)** and crack tip `(60.02, 49.53) mm` (`4.98 mm` far-right bending-hinge tail remaining of `65 mm` width).

## 4. Cost Accounting (`C3_R125_NOLS_COST_ACCOUNTING.json`)

- **Severance-spine SOLVEs** (C00, C01–C04, C06L, C07D; 7 jobs): `12,430.0 s` (`207.17 min` walltime).
- **All accepted SOLVEs** (incl. C05; 8 jobs): `13,755.0 s` (`13,450.0 s` CPU).
- **Total DCs** (15 jobs, all Exit 0): `452.0 s` (`363.0 s` CPU).
- **Grand total incl. all 7 rejected/failed attempts**: `17,287.0 s` (`288.12 min` walltime).

## 5. Artifacts & Figures

- `results/validation/adaptive_increment_controller_v1/C3_R125_NOLS_CYCLE_METRICS.json`
- `results/validation/adaptive_increment_controller_v1/C3_R125_NOLS_FULL_HISTORY.csv` (`1,449` rows)
- `results/validation/adaptive_increment_controller_v1/C3_R125_NOLS_COST_ACCOUNTING.json`
- `results/validation/adaptive_increment_controller_v1/figures/fig_c3_r125_nols_load_disp.{png,pdf}`
- `results/validation/adaptive_increment_controller_v1/figures/fig_c3_r125_nols_sequence.{png,pdf}`
- `results/validation/adaptive_increment_controller_v1/figures/fig_c3_r125_nols_crack_meshes.{png,pdf}`
