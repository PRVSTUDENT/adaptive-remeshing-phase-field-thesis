# Method C Case 3 Package 312 R4: `1426865.mmaster02` Failure Forensics, Offline Physics Audit, and 4-Step RIKS-Stabilized Hold/Advance Remedy

- **Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)
- **Task ID:** `METHOD-C-CASE3-PKG312-R4-20261209`
- **Package:** `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc` (**R4**)
- **Cumulative PBS Submissions Preserved:** `116` (`0` new submissions during this diagnosis and R4 preparation)
- **Frozen Assets Unchanged:**
  - N1 Donor (`imfd026` `RES-IMFD026-N1-SOLVE-20261208-003`): `PK_C3_STAGE_N1_C0_CONSTR.inp` (`1401D3587ABFE3E7C139CEC2E0768CABF1A846E1B17BB3C052972F872A87CBA2`), `PK_C3_STAGE_N1_C0_CONSTR_terminal_donor_state.npz` (`0994689F1FB181345BBB12B29E642E42F67EADB56CA1FB15BB47DE949ED2483A`), `PK_C3_STAGE_N1_C0_CONSTR_scientific_audit.json` (`025B66006F808CFAE3C9EE698E45262A9008B3178763A30969C24648505F6F93`)
  - Coupled Constrained UEL: `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for` (`DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`)
  - Shared GP Engine: `scripts/state_transfer/isoparametric_gp_transfer.py` (`6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`)
  - N2 Conformal Canonical Mesh: `C4DA2F2E46EE62EFF6DA1EA78BDDD4661D10794385C28DD2CD27FD3AA76D9D53` (`6,360` physical elements: `5,344` Q4 + `1,016` T3; `6,076` phase nodes; `22,392` GPs)
  - N2 Transferred State NPZ: `PK_C3_STAGE_N2_C1_CONSTR_transferred_state.npz` (`7E1AC46BBCDFC494B2C17F8BEC5F5182D93441059FFD1BAE8DF901829716FABF`, `0` fallbacks, `0` healing violations across `59,914` sampled points)
  - Verification Figures: `results/figures/method_c_case3_n2/fig_n1_to_n2_mesh_refinement_comparison.png` (`759F4445F5FAF041A21CC0594390A98F35E731B8516E247F6A318002B96AB99C`), `results/figures/method_c_case3_n2/fig_n2_f1852_marking_and_gp_transfer.png` (`610868AADBE2FF1C70CDE129C744A447538F0540B7D83D1AC61228C47DD2EAF8`)

---

## 1. Forensic Diagnosis of Failed Dependent N2 Solve `1426865.mmaster02`

PBS job `1426865.mmaster02` (`M1_MC_C3_STAGE_N2_SOLVE`, manifest `30748E804273CA91317D80C18E57529AF0292A25A5D860BC5883A131D2647B03`, reservation `RES-M1C3-N2-30748E804273-M1_MC_C3_STAGE_N2_SOLVE`, `1` CPU, `16` GB, `mnode098/0`) passed `verify-solve-precondition`, compiled `f42_mixed_uel_v3_r2.for`, and executed Abaqus 2023 cleanly through Step 1 Increments `1..23`, then terminated with **`Exit_status = 1` (`86` s CPU, `88` s wall)** at Increment `24` with terminal executed Attempt `3` (`dt = 1.0e-6`; proposed fourth cutback was not executed, `***ERROR: TIME INCREMENT REQUIRED IS LESS THAN THE MINIMUM SPECIFIED`).

All evidence is preserved in `results/validation/evidence_stage_n2_1426865_solve_fail/` (`.sta`, `.msg`, `.dat`, `_stdout.log`, `pbs_...log`, `qstat_xf_1426865.txt`, `uel_energy_balance.csv`, `uel_u5_state_audit.csv`, `uel_commit_rollback_audit.csv`, and accessible `.txt` mirrors).

### 1.1 Exact Observed Trajectory & Root Causes

1. **Defect 1 — Evaluator vs. Deck Step Contradiction (`Step-1-Hold`):**
   - `state_transfer_and_deck.py` (R1–R3) emitted `Step-1-Hold` using default linear-ramped `*STATIC` (`0.25, 1.0, 1.0E-06, 0.25`) without `*AMPLITUDE`, ramping `N_RP u2` linearly from `0.0` at `t=0` to `0.05753526875958086 mm` at `t=1.0`.
   - Meanwhile, `evaluate_hold_and_continuation_results()` requires `|u2_rp - donor_u2_mm| <= 1.0e-6 mm` on every Step-1 Hold increment. A linear ramp starting from `u2 = 0` fails `hold_u2_constant_ok` already at Increment 1 (`u2 = 0.0143838 mm`).

2. **Defect 2 — Non-RIKS `*STATIC` Aborted on Physical Snap-Back / Softening (`u2 = 0.047593 mm`):**
   - **Increments 1–8 (`t = 0.25 .. 0.5903`, `u2 = 0.014384 .. 0.033965 mm`):** Reaction force rose linearly (`RF2 = 1.0326 .. 2.4376 kN`, secant stiffness `71.79 kN/mm` vs. N1 terminal `72.62 kN/mm`, `-1.14%`). Crack-tip damage `d >= 0.5` remained locked by negative PDAS multipliers (`lam(1001093) = -3.39e-5`) at `309` nodes (`tip_x = 12.4316 mm`).
   - **Increments 9–11 (`t = 0.7090 .. 0.7683`, `u2 = 0.040792 .. 0.044205 mm`):** Tip Gauss-point driving energy `psi+` exceeded mapped `H` (e.g., `E3806`: `0.003583 -> 0.006173`, `E5450`: `0.005602 -> 0.008855`) while `lam(1001093)` relaxed from `-3.39e-5` to `-8.08e-6`.
   - **Increment 12 (`t = 0.8128`, `u2 = 0.046765 mm`, `RF2 = 3.3372 kN`):** Tip PDAS multipliers hit `0.0`, releasing the tip active set (`d >= 0.5` advanced to `318` nodes, `tip_x = 12.5460 mm` at node `1000445`).
   - **Increments 13–23 (`t = 0.8239 .. 0.8272`, `u2 = 0.047405 .. 0.047593 mm`):** `RF2` peaked at **`3.36970 kN`** (Inc 14, `u2 = 0.047445 mm`), `E_elas` peaked at **`0.080023 kNmm`** (Inc 19) then turned downward (`0.079995 kNmm` at Inc 23) as `E_frac` climbed (`0.01025 -> 0.01153 kNmm`), and `d >= 0.5` propagated to `329` nodes (`N1000465 (12.8309, 69.6395) d = 0.5432`). Abaqus logged **`35` negative eigenvalue warnings**, executed `14` cutbacks, and aborted at `t = 0.82719` (`N1000445` residual `1.175e-6`).
   - N1 itself exhibited snap-back (`0.05115 -> 0.04892 mm` in its `*STATIC, RIKS` Step 2); plain non-RIKS `*STATIC` on N2 cannot traverse softening/snap-back instabilities.

---

## 2. Offline Physical Mechanism Audit (Zero Abaqus / Zero PBS Submissions)

Direct inspection of `N1` (`4,671` elements) vs. `N2` (`6,360` elements) and offline `scipy.sparse` coupled PDAS solves establish why `N2` initiated forward propagation below N1's terminal displacement:

1. **Bourdin Discrete Fracture-Toughness Reduction Across Refinement (`~42.7%` Drop):**
   - On coarse donor N1 around `(12.13..12.60, 69.52..69.99) mm`, element diagonal sizes are `h ~ 0.699 .. 0.745 mm` vs. `l0 = 0.285 mm`, giving AT2 numerical toughening `1 + h/(2 l0) = 2.226 .. 2.308`.
   - On N2 (`core_h_max = 0.1124 mm`), tip elements shrink to `h ~ 0.168 .. 0.190 mm` (`1 + h/(2 l0) = 1.295 .. 1.334`, `~42.7%` lower effective discrete toughness), lowering the critical propagation load on the refined zone.
2. **Offline Coupled Fixed-`u2` PDAS Solution at `u2 = 0.05753526875958086 mm` (`task-1112`):**
   - Pure elastic mapped equilibrium at `d = d_lb_mapped` (`Stag 0`): **`RF2 = 4.140971 kN` (`-0.89%` vs. N1 `4.178104 kN`)**, confirming stiffness and mapping fidelity (`E_el = 0.11913`, `E_frac = 0.01000 kNmm`).
   - Full coupled converged PDAS equilibrium (`Stag 216`, `dd_max = 9.80e-9`): crack propagates forward across the refined core to **`tip_x = 14.9343 mm`** (`d >= 0.5`: `313 -> 351` nodes, `E_el = 0.10572`, `E_frac = 0.02102 kNmm`) and settles at **`RF2 = 3.674979 kN` (`-12.04%` vs. N1 `4.178104 kN`)**.
3. **Incremental Offline Path (`u2 = 0.040 -> 0.067535 mm`, `task-1124`):**
   - `u2 = 0.0400 mm`: `RF2 = 2.86861 kN`, `tip_x = 12.4316 mm` (pre-instability, matches `1426865` linear regime).
   - `u2 = 0.0475 mm`: `RF2 = 3.37520 kN`, `E_el = 0.08016 kNmm` (matches `1426865` Inc 23 `3.36167 kN` / `0.08000 kNmm`).
   - Post-Hold `u2 = 0.067535 mm`: `RF2 = 4.16649 kN`, `E_el = 0.14069`, `E_frac = 0.02547`, `tip_x = 15.3810 mm`.

**Critical Scientific Uncertainty Pre-Declaration:** Replacing non-RIKS `*STATIC` with R4's RIKS-stabilized schedule is expected to eliminate `1426865`'s limit-point crash (`Exit_status = 0`), but because the `-42.7%` Bourdin toughness reduction is intrinsic to the unmodified coupled model on N1->N2, `Step-3-Hold-Exact` is predicted (~`-12%`) to fail the frozen `+/- 5.0%` Hold reaction-force gate (`[3.9692, 4.3870] kN`). Per scientific protocol, all frozen thresholds remain unchanged; if Hold fails `5%`, `evaluate_hold_and_continuation_results` rejects Hold and Advance (`eligible_for_next_donor = False`) and halts before N3.

---

## 3. Package 312 R4 Implementation Summary

1. **`models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/state_transfer_and_deck.py`:**
   - Replaced the single linear-ramped `Step-1-Hold` in `build_stage_n2_step_lines_validated()` with a 4-step RIKS-stabilized schedule preserving exact `FIELD=DISPLACEMENT` (`1.0E-08, 1.0E-08`) and 8-field `FIELD=ROTATION` (`1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08`) controls on all 4 steps:
     - `Step-1-Preload` (`*STATIC`, `0 -> 0.0400 mm`, strictly pre-instability).
     - `Step-2-Hold-RIKS` (`*STATIC, RIKS`, `0.0400 -> 0.05753526875958086 mm`, `max_arc = 0.01`, `stop_u2 = 0.05753526875958086`).
     - `Step-3-Hold-Exact` (`*STATIC`, `1.0, 1.0, 1.0E-06, 1.0`, `N_RP u2 = 0.05753526875958086 mm` exact Hold lock & RIKS-step separator).
     - `Step-4-Advance` (`*STATIC, RIKS`, `0.05753526875958086 -> 0.06753526875958085 mm`, `stop_u2 = 0.06753526875958085`).
2. **`models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/hpc_controller.py`:**
   - Added `_parse_inp_step_schedule()` to detect 2-step vs. 4-step decks automatically while keeping all legacy 2-step negative controls (`unexpected_step_3`, `hold_u2_excursion`) strictly active.
   - Across all Steps `1..4`, enforces `sl.audit_full_geometry_case3_increment` residual thresholds, `FIL vs LOP2_COMMIT <= 1e-6`, exact coverage, history monotonicity (`dH >= -1e-12`), mapped irreversibility (`<= 1e-7`), raw `[0, 1]` bounds, exact `Step-3-Hold-Exact` displacement lock (`<= 1e-6 mm`), `5%` Hold force continuity, `Step-4-Advance` endpoint (`+/- 1e-4 mm`), and notch-connected spatial growth.
   - Updated manifest `historical_cumulative_pbs_submissions = 116`.
3. **Generated R4 Artifacts & Hashes (`run_case3_stage_n2_n3_pkg312.py --prepare-n2`):**
   - `PK_C3_STAGE_N2_C1_CONSTR.inp`: `A576472F352402257CA1534CE7703E19575062906B4766C6EC2445405DA3440E`
   - `M1_MC_C3_STAGE_N2_AUTHORIZATION.json`: `02A9CBF6B6929FDAA2759880457324F83D5B0F98A93616F1EB9F5F4197674E69`
   - `PACKAGE_MANIFEST.json`: `0EDE930652D46251CABAE1C61C738995B836C61B0C643FB575A6CEAFB37275C5`
   - `PK_C3_STAGE_N2_C1_CONSTR_transfer_and_deck_audit.json`: `5AFF5935726EF4EF55E55D4D72E8C72159A8B36A49CBAA4F40F16261DB87946D`
   - `case3_stage_n2_pkg312_r2_machine_evidence.json`: `2D3BB6E09065C565036B2E11594FE44F2BAF9BBCDFADAE8B4818B6725EEA0C51`
