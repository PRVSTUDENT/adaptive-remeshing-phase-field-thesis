# C2 R15 `cycle23` Offline Diagnosis — DOF3 Pinning / `CONST_HOLD` Shock & Boundary Slivers

Date: 2026-12-24 (read-only offline analysis; zero HPC submission; C2 R14 `1431417` severance preserved at `0.0843%` peak).
Analyst: `research` subagent (`flash`) + Agent2 (`Gemini Helium (High)`).

## 1. Side-by-Side Comparison (`R15` `0.75W` vs `R14` `0.85W`)

| Metric | R15 `c22` (`h1_r2`) | R15 `c23` (`h0_r2`/`h1_r2`) | R14 `c22` (`h1_r1`) | R14 `c23` (`h0_r1`) |
|---|---|---|---|---|
| Status | `ACCEPTED_DOCUMENTED_SNAP` | `REJECTED_NONCONVERGENCE` (h0–h3, 250 iters / 10 cutbacks) | `ACCEPTED_DOCUMENTED_SNAP` | `ACCEPTED_DOCUMENTED_SNAP` (`severance_reached=true`) |
| `rf2_end_kN` (% peak `0.54208164`) | `0.18203183` (`33.5802%`) | failed Step-1 Inc 1 (`u2_hold=0.0077151429`) | `0.29434945` (`54.2998%`) | `0.00045687845` (`0.0843%`) |
| `final_stage_band` trigger / `tip_x` | `0.75` / `0.780318` | `0.75` / `0.946241` | not triggered | `0.85` / `0.887505` |
| `band_elem_count` / `h_max_mm` | `5535` / `0.003733` | `7676` / `0.003685` | N/A | `6619` / `0.003733` |
| Total `elems` / `n_nodes` (`q4`/`t3`) | `12176` / `10023` (`7316`/`4860`) | `13573` / `10909` (`7690`/`5883`) | `9448` / `7437` (`4893`/`4555`) | `12848` / `10305` (`7202`/`5646`) |
| `damage_pin` count (`tol=0.05`) | `139` | `315` (`188` at `x>=0.70`) | N/A | `234` (`74` at `x>=0.70`) |
| `distorted_after` (post-loop log) | `165` (`deficit=4414.18`) | `103` (`deficit=4025.15`) | N/A (`<20deg`: `76`) | `71` (`deficit=2398.70`) |
| `min_q4_jacobian` / `min_t3_area` | `1.323e-7` / `8.743e-7` | `1.323e-7` / `7.046e-7` | `1.323e-7` / `8.745e-7` | `1.323e-7` / `8.743e-7` |
| `x >= 0.85` `<20deg` / `<15deg` / `<10deg` | `90` / `18` / `7` | `57` / `31` / `13` (recon.) | `0` / `0` / `0` | `1` / `0` / `0` |

Note: `prepare_meta.json` always logs `nodes_moved=0, sweeps_used=1` because `refine_multilevel_red_green_from_base` repairs at the end of every iteration, and `build_red_green_receiver` runs one redundant post-loop repair call and logs only that call.

## 2. Root Cause Findings

1. **Boundary slivers increased under `0.75W`, NOT touching saturated DOF3 nodes**:
   - Triggering at `0.75W` (one cycle early) produced `90` `<20deg` (`7` T3 `<10deg`) elements in `x>=0.85` at `c22` and `57` (`13` T3 `<10deg`) in reconstructed `c23` along fixed `x=1.0`, because `repair_distorted_elements` locks `abs(x - x1b) <= 1e-9`.
   - Zero (`0`) nodes with `d >= 0.80` in `x >= 0.70` touch any `<20deg` element (`x >= 0.85` slivers have `d ~ 0.06..0.11`). All `11` unpinned near-saturated (`0.85 <= d < 0.95`) sliver-adjacent nodes sit identically at the slit root `(0.500, 0.499..0.502)` in both R14 and R15.
2. **Actual `Step-1 Inc 1` divergence mechanism (`node 4057` DOF3, `node 172` DOF3)**:
   - R15 `c22` snap amplification advanced `tip_x` to `0.946241 mm` (`33.58%` peak), entering `c23` with `315` pinned DOF3 nodes (`188` at `x>=0.70`) vs `234` (`74`) in R14, and `106` unpinned `0.85<=d<0.95` distal nodes vs `39`.
   - In `write_cycle_deck` (`autonomous_driver_abaqus.py`), `Step-1-Hold` initializes `U3 = 0` at all nodes while applying `N_DAMAGE_PINNED, 3, 3, 1.0` and `N_RP, 2, 2, u2_hold` via `t`-independent `CONST_HOLD` (`1.0` from `t = 0`).
   - `node 172` (`0.594045, 0.531175`) jumps `Delta U3 = 1.0` on Inc 1 Iter 1; `node 4057` (`0.752729, 0.668145`, `d = 0.2718`, `0.0025 mm` above the `0.75W` band corner `y_hi = 0.665656`) oscillates across `IENFORCE`'s `C_V = D_LB_N - U3 = 0` penalty discontinuity.
   - Because `CONST_HOLD` is `t`-independent, Abaqus cutbacks (`0.1 -> 1e-9`) and Step-2 `advance_mm` halving (`h0..h3`) solve the exact same unrelaxed Step-1 system identically (`250 iters / 10 cutbacks`).

## 3. Smallest Generalizable Fixes (No Gate Weakening, No Hard-Coded Path, Frozen UEL Untouched)

1. **Primary (`write_cycle_deck` in `autonomous_driver_abaqus.py`)**: Ramp `CONST_HOLD` in `Step-1-Hold` over `t in [0, 0.5]` (`0 -> 1`, `dt0=0.05`) followed by constant `1.0` over `t in [0.5, 1.0]`, so time-step cutbacks actually relax the `N_DAMAGE_PINNED` / `N_RP` increment without altering the `t=1` hold state (`u2_hold`, `DOF3=1`), the UEL, or any gate.
2. **Secondary (`repair_distorted_elements` in `conforming_green_refiner.py`, if early band triggers are used)**: Allow 1D tangential sliding on straight non-BC outer plate edges (excluding corners and `top/bottom/pin` nodes) so Green-closure boundary triangles abutting `x = 1.0` can be smoothed.
3. **Operational status**: C2 R14 (`0.85W`, `0.0843%` peak) remains preserved; no C2 R15 rerun submitted. Ready to apply Fix #1 if any active run encounters Step-1 `CONST_HOLD` shock.
