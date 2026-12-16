# Native Restart Qualification (`RC03` & `EXP_V5_R1`), `1429182` B45K Forensics & Donor Trigger Analysis

## 1. `RC03` & `EXP_V5_R1` Cross-Run Restart Dependencies

`EXP_V5_R1` cross-run Abaqus `*RESTART, READ` checkpoint restoration remains **UNQUALIFIED** (`UNQUALIFIED_PENDING_EXP5R1_RC03_NATIVE_RESTART_PARITY`, enforced fail-closed by `verify_native_rollback_qualification` in `adaptive_increment_controller.py`).

### Minimum Qualification Sequence Required to Lift the Restart Block

1. **Completed prerequisite — RC03 V4 R3 Stage 1 (`HOLD_DATACHECK`)**:
   - Job `1429183.mmaster02` (`c3_c07q_a1_s1_hold_dc_r3`) completed `Exit_status = 0` (`00:00:16`, `mem 386032kb`, `ANALYSIS DATACHECK COMPLETE`) using `f42_mixed_uel_restart_aware_rc03_v4_r3.for` (`83AB2F60CE8F2713CE54F1CB2FE919B356BA72BCCC89FFBE0771DDF804665AB5`).
   - Reviewed and authorized strictly as `DATACHECK_ONLY` by `HND-C22R-RC03R3-20261216-001`.
2. **Stage 2 — Authenticated Hold Solve (`NOT_AUTHORIZED`)**:
   - Execute `RC03` Stage-2 hold solve generating `cb_hold_receipt_v2.manifest` and 64-bit snapshot (`A6CBSTATE_v2`), auditing equilibrium, `d_lb <= d <= 1`, KKT, and zero healing.
3. **Stage 3 — Cross-Run `*RESTART, READ` Parity Solve (`NOT_AUTHORIZED`)**:
   - Restart (`RL_MODE = 2`) from the Stage-2 checkpoint on an identical discretization and verify exact parity (`|delta| <= 1e-7`) across nodal `U1/U2/U3`, element/GP `H`, committed lower obstacle `d_lb`, reaction force `RF2`, and elastic/fracture energies, plus Stage-4 forward continuation (`NOT_AUTHORIZED`).
4. **`EXP_V5_R1` (`40D3803C`) Benchmark Restart Parity**:
   - Even after Case 3 `RC03 R3` (`83AB2F60`) completes Stage 3, `EXP_V5_R1` (`40D3803C`) uses its own `cb_committed_state_v3.bin` / `cb_hold_receipt_v3.manifest` schema (`CROSS_BENCHMARK_ACCEPTANCE_MATRIX.json:27` `restart_parity = "UNVERIFIED"`). Multi-advance native external control (`EXP-01..EXP-04`) additionally requires a verified Stage-2 -> Stage-3 `*RESTART, READ` parity receipt matching `(uel_sha256, inp_sha256, donor_sha256)` on-disk (`evidence_path` + `evidence_sha256`).

---

## 2. Case 3 `B45K` (`1429182.mmaster02`) Terminal Recovery

Inspected directly under `/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/`:
- **Scheduler & Watchdog Classification**: `job_state = F`, `Exit_status = 247`, `walltime = 07:55:10` (`28507.324s` elapsed; terminated cleanly by `n2_execution_guard.py` watchdog `TOTAL_WALL_LIMIT_EXCEEDED_28500.000s`, signal `15`/`-9`), preserving coherent solver outputs in `attempts/c3b45k_riks_solve_v4_1429182.mmaster02/stage/`.
- **Increment & RIKS Progress**:
  - `1,896` unique accepted increments (`62` in Step 1 + `1,834` in Step 2).
  - Peak reaction force: **`RF2_peak = 4.3138020 kN`** at **`U2 = 0.055787187 mm`**.
  - Last converged increment (**Step 2, Increment 1834**, `4` equilibrium iters, `0` SDI):
    - `LPF = 0.039875`, total arc length `2.84`, arc increment `2.000E-03`.
    - **`U2 = 0.10781812 mm`**, **`RF2 = 1.5670853 kN`** (`63.67%` post-peak load drop from `4.313802 kN`).
    - **`E_elastic = 0.08448010 kN*mm`**, **`E_fracture = 0.10447156 kN*mm`**, **`E_total = 0.18895166 kN*mm`**.
- **Partial Comparison Assessment**:
  - `.odb` (`36 GB`) exists on cluster scratch (`C3_B45K_RIKS_SOLVE.odb`), alongside `.res` (`7.7 MB`), `.dat` (`1.2 MB`), `.sta` (`158 KB`), `.msg` (`7.8 MB`), and `uel_energy_balance.csv` (`180 KB`).
  - A **partial matched-displacement comparison IS possible** over `0 <= U2 <= 0.107818 mm` (covering initial peak & substantial `63.67%` softening), while terminal failure past `0.107818 mm` was censored by the `28,500s` watchdog cutoff. (Nodal/GP `d_max` inside the `36 GB` `.odb` was not extracted in this lightweight query.)

---

## 3. Case 1 Virgin Donor Damage Trigger Finding (`u0 = 0.008850 mm`)

Using the unmodified staggered Q4/T3 solver (`RealStaggeredCase1Backend`) ramped causally from `d = 0, H = 0`:
- `u2 = 0.00500 mm`: `rf2 = 0.669404 kN`, `d_max = 0.183662` (`< 0.50`)
- `u2 = 0.00700 mm`: `rf2 = 0.901135 kN`, `d_max = 0.386383` (`< 0.50`)
- `u2 = 0.00800 mm`: `rf2 = 1.002734 kN`, `d_max = 0.538843` (**`>= 0.50` F1852 trigger ALREADY crossed!**)
- `u2 = 0.00850 mm`: `rf2 = 1.047898 kN`, `d_max = 0.642202` (`>= 0.50`)
- `u2 = 0.00885 mm`: `rf2 = 1.073565 kN`, `d_max = 0.753728` (`>= 0.50`)

**Finding**: Under the registered causal trigger `max(d) >= 0.50`, refinement **should have activated earlier during the Step-1 ramp (`u2 <= 0.00800 mm`)**, well before reaching the `0.008850 mm` checkpoint (`d_max = 0.753728`). Starting refinement only at `0.008850 mm` delays Cycle-1 causal refinement past substantial crack-tip localization.

---

## 4. Independent Case 2 (`EXP-02`) & Canonical Seven-Hole Case 4 (`EXP-03`) Donor Prerequisites

- **Case 2 (`EXP-02`)**: Update `PK_C2_C00_EXP5_DONOR.inp` (`DB8925D2`, `2,906` physical elements, `Step-1` to `0.005000 mm`, `Step-2 *STATIC, RIKS`) from `EXP_V5` (`457CBAA0`) to `EXP_V5_R1` (`40D3803C`) + `cb_obstacle_v1.txt` / `U3` nodal print, run Stage-1 Datacheck, then Stage-2 C00 Donor Solve + `G_CKPT` audit (historical `1429165` inadmissible: `60/98` frames healed from `u2 = 0.005050 mm`).
- **Canonical Seven-Hole Case 4 (`EXP-03`)**: Port `PK_F1726_SEVEN_HOLE_COARSE.inp` (`098B954F`, `2,566` physical elements: `2,465` quads + `101` tris; currently legacy `f1720_direct_coupling_uel.for` with `VARIABLES=18` and `Step-1` to `0.0050 mm` -> `Step-2` to `0.0070 mm`) to `EXP_V5_R1` (`40D3803C`) `VARIABLES=18`/obstacle contract, qualify a seven-hole multi-front `FIX-13` `slit_y=None` adapter (`certify_hierarchical_continuum_preservation == 1.0`), then execute Stage-1 Datacheck and Stage-2 seven-hole C00 Donor Solve.
