# Method C Production / Phase 1b Artifact Inventory, Bounded Continuity Checks, and Scientific Proposal for Triangle Gauss-Point History Transfer Verification

**Document ID:** `METHOD-C-PROD-PHASE1B-INVENTORY-PROPOSAL-20261206`  
**Overarching Goal:** `THESIS_TRANSFER_ENERGY_GAP_CLOSURE_V1` (`OPEN`; prior review `HND-THESIS-TRANSFER-GAP-20261206-003` issued `APPROVE` on v2 audit/thesis edits with next action `WAIT` and does **not** authorize or approve this new inventory or proposal)  
**Active Research-Contract Scope:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (Package 171 / Method C transfer verification)  
**Primary Reference Baseline:** Highly refined standard FEM/phase-field baseline (`1425932`, `1425934`, `1425936`, and Case 3 normal baseline), **not** external paper equal-model validation  
**Structured Machine Inventory:** [method_c_prod_phase1b_inventory_and_continuity.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/method_c_prod_phase1b_inventory_and_continuity.json) (SHA-256: `23D1E6E0DD9C24F322BE3F7D039B2071BF47FDC33B6A09671319F96844C15A46`)

---

## Part 1: Offline / Read-Only Artifact Inventory and Bounded Continuity Checks

### 1.1 Inspection Scope and Governance Constraints

- Remote cluster paths were inspected strictly read-only via `.agents/scripts/Invoke-GuardedSsh.ps1` targeting explicit known run directories only (no raw `ssh`, no recursive tree scans, no `.odb` or bulky binary downloads, zero secret leakage, zero HPC job submissions).
- Missing or overwritten files are reported strictly as `MISSING`.
- Distinct solver job identities are never merged: regenerated ODB runs (`1425933`, `1426087`, `1425937`) are distinguished explicitly from the original production runs (`1425914`, `1425915`, `1425158`), and historical November 24 local runs (`D:\mc3_local\case{1,2,5}_full_run`) are distinguished from December 5 final-stage-band production and regeneration runs.
- Frozen user subroutines remain bitwise unchanged:
  - Case 3 / production Method C `f42_mixed_uel.for`: `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
  - Root audit reference `uel_sha256_root` (v2 audit record): `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`

### 1.2 Inventory Summary (Production Runs `1425914`, `1425915`, `1425070`, `1425158` and `phase1b`)

| Run / Dataset | Job ID | Exact Path | `.odb` Availability | `uel_energy_balance.csv` | Restart `.inp` (`*INITIAL CONDITIONS`) & `_state.json` | Operator & Material Params (`l0`, `Gc` [kN/mm]) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Case 1 Final-Stage Prod** | `1425914.mmaster02` | `/scratch/pr21vyci/runs/method_c_final_stage_band/case1` | `MISSING` (purged; `remaining_bulky_binaries: []`) | `PRESENT` **Cycle 4 only** (`3,667` B, `38` lines, `2026-12-05 10:57:30 +0100`, SHA `420940C5...`); Cycles 0-3 overwritten (`MISSING`) | `COARSE_JOB1`, `CYCLE1..4`, `CYCLE4_pre_final_stage.inp` `PRESENT`; lightweight `*_state.json` (no arrays); `*_damage_field.json` (Step-2 terminal `d_nodal` only) | `transfer_state_fields` (`5EE59E77...`), constant `l0=0.0075`, `Gc=0.002700` |
| **Case 2 Final-Stage Prod** | `1425915.mmaster02` | `/scratch/pr21vyci/runs/method_c_final_stage_band/case2` | `MISSING` (purged; `remaining_bulky_binaries: []`) | `PRESENT` **Cycle 4 only** (`6,480` B, `67` lines, `2026-12-05 10:51:35 +0100`, SHA `CDE8A55C...`); Cycles 0-3 overwritten (`MISSING`) | `COARSE_JOB1`, `CYCLE1..4`, `CYCLE4_pre_final_stage.inp` `PRESENT`; lightweight `*_state.json` (no arrays); `*_damage_field.json` (Step-2 terminal `d_nodal` only) | `transfer_state_fields` (`22141D56...`), constant `l0=0.0075`, `Gc=0.002700` |
| **Case 3 Extended Cost Prod** | `1425070.mmaster02` | `/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_method_c` | `PRESENT_REMOTE_ONLY` (61 ODBs, ~17.97 GB total; **not downloaded**) | `PRESENT` **Cycle 60 only** (`466` B, `5` lines, `2026-11-29 08:11:29 +0100`, SHA `E00C2CB6...`); Cycles 0-59 overwritten (`MISSING`) | All 61 `.inp` and Step-2 `*_state.json` (2.7-7.1 MB) `PRESENT` remotely; local `case3_odb_comparison_data.json.gz` has 18 cycles Step-2 `SDV1` only | `transfer_gp_history` (`8B995373...`, affected), constant `l0=0.2850`, `Gc=0.002280` |
| **Case 5 Extended Cost Prod** | `1425158.mmaster02` | `/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_method_c` | `MISSING` (purged) | `PRESENT` **Cycle 4 only** (`4,249` B, `44` lines, `2026-11-30 12:57:53 +0100`, SHA `1B2CDD26...`); Cycles 0-3 overwritten (`MISSING`) | `COARSE_JOB1`, `CYCLE1..4.inp` `PRESENT`; lightweight `*_state.json` (`4.2-7.6` KB, no arrays); no `*_damage_field.json` | `transfer_state_fields` (`C55FC4F6...`), constant `l0=0.0080`, `Gc=0.002700` |
| **Phase 1b Validation (`C48->C52` repo / `C49..C53` local)** | Local Windows Abaqus (`D:\mc3_local\`) | Repo: `models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation` (24 files `C48_PHYS..C52`, bitwise identical to `D:\mc3_local\validation_phase1b`); Donor `C48`: `D:\mc3_local\full_run` | `PRESENT` locally (`C48` donor + `C49..C53` receiver ODBs with `Step-1-Hold` & `Step-2-Advance`) | `PRESENT` **Cycle 53 only** (`373` B, `4` lines, `2026-11-24 06:23:47`, SHA `E0D82DE5...`); Cycles 49-52 overwritten (`MISSING`) | `C48_state.json` (`D8F51CA3...`) + `C49..C53.{inp,dat,sta,_state.json}` `PRESENT` (`C53` local only) | `c3_orch.transfer_gp_history` (`9DDE7BB8...`, affected), constant `l0=0.2850`, `Gc=0.002280` |
| **Local ODB Regen (`1425933`, `1426087`, `1425937`)** | `1425933`, `1426087`, `1425937.mmaster02` | `runs/damage_odb_regen/case{1,2,5}_adaptive` (and `/scratch9/pr21vyci/runs/damage_odb_regen/...`) | `PRESENT` locally (all 15 `.odb` files `C0..C4` verified by SHA-256 in manifest) | Case 5 `uel_energy_balance.csv` on `/scratch9` matches `1425158` **bitwise** (`1B2CDD26...`) | Bitwise-identical `*_PHYS.inp` meshes and matching `METHOD_C_CASE{1,2,5}_FULL_RUN_SUMMARY.json` values (`FREQUENCY=1` vs `5` in Case 1 Step-2 `*OUTPUT`) | Matches production `transfer_state_fields` and constant `Gc` per case |
| **Local Historical Runs (Nov 24)** | Local Windows runs | `D:\mc3_local\case{1,2,5}_full_run` | `PRESENT` locally (`6`, `5`, `11` cycles, `final_area = None`) | `PRESENT` (final cycle only per dir) | Separate pre-Dec-5 local runs; preserved strictly separate from `1425914`/`1425915`/`1425158` | Pre-final-stage-band local orchestrators |

#### Why Production Per-Cycle Energy CSVs Were Lost

`f42_mixed_uel.for` opens and writes `uel_energy_balance.csv` directly in the shared solver working directory without cycle-prefixed renaming. Each subsequent adaptive cycle in the single-job orchestrators (`1425914`, `1425915`, `1425070`, `1425158`, and local `phase1b`) overwrote `uel_energy_balance.csv`, leaving only the terminal cycle (`Cycle 4`, `Cycle 60`, or `Cycle 53`) on disk and rendering earlier cycles' CSVs `MISSING`.

### 1.3 Bounded Continuity Checks on Recoverable Evidence

**Uncertainties & Limitations Explicitly Preserved:**
1. ODB `SDV1`, `SDV17` (`E_frac`), and `SDV18` (`E_el`) are stored in 32-bit `float32` precision (`~1e-7` relative) and summed at `IP=1` per UEL convention (where `f42_mixed_uel.for` stores integrated element fracture and elastic energies in `SDV17` and `SDV18`).
2. Restart `*INITIAL CONDITIONS, TYPE=SOLUTION` decks serialize values to `%0.7e` ASCII precision (`~1e-6` MPa rounding band at `phase1b` history magnitudes).
3. All multi-cycle remesh transitions below involve **nonmatching discretizations** (`donor_elems != receiver_elems`) except Case 1 `C1->C2`, Case 2 `C1->C2->C3`, and Case 5 `C1->C2->C3->C4` fixed-corridor cycles; small `E_frac`/`E_el` jumps across nonmatching meshes are **not** established as exclusively spatial re-discretization plus interpolation residual—observed differences carry unisolated uncertainty from Step-1 equilibrium/solver tolerance adjustments, `float32`/`%0.7e` serialization rounding, and mapping artifacts (including `c3_orch.transfer_gp_history` on Case 3 / `phase1b`), rather than exact conservation.
4. `Gc` and `l0` remain strictly constant within every run examined (`0.002700` kN/mm in Cases 1, 2, 5; `0.002280` kN/mm in Case 3 / `phase1b`), eliminating cross-cycle `Gc`-change confounding in these runs.

#### A. Final-Cycle `uel_energy_balance.csv` Endpoints (Remote Production & Local Phase 1b)

| Run (`Cycle`) | `Step 1 Inc 1` (`t_step=1.0`) `E_el` / `E_frac` / `E_tot` [kN*mm] | `Step 2` Terminal Inc `E_el` / `E_frac` / `E_tot` [kN*mm] | Within-Cycle Step-2 `E_frac` Monotonicity |
| :--- | :--- | :--- | :--- |
| **`1425914` Case 1 (`C4`)** | `1.7990500e-3` / `1.8676169e-3` / `3.6666669e-3` | `Inc 36`: `2.6688140e-6` / `2.7768505e-3` / `2.7795193e-3` | Monotone increasing (`36/36` steps) |
| **`1425915` Case 2 (`C4`)** | `2.1135579e-3` / `7.5097958e-4` / `2.8645375e-3` | `Inc 65`: `4.3223757e-6` / `1.9845687e-3` / `1.9888911e-3` | Monotone increasing (`65/65` steps) |
| **`1425070` Case 3 (`C60`)** | `2.7673317e-4` / `2.8873409e-1` / `2.8901083e-1` | `Inc 3`: `2.3048222e-4` / `2.8876530e-1` / `2.8899578e-1` | Monotone increasing (`3/3` steps) |
| **`1425158` Case 5 (`C4`)** | `8.4453657e-4` / `1.0738536e-3` / `1.9183902e-3` | `Inc 42`: `5.0139927e-4` / `1.2871860e-3` / `1.7885852e-3` | Monotone increasing (`42/42` steps) |
| **`phase1b` Case 3 (`C53`)** | `2.0455864e-1` / `4.0526110e-1` / `6.0981974e-1` | `Inc 2`: `1.6141427e-1` / `4.2175049e-1` / `5.8316476e-1` | Monotone increasing (`2/2` steps) |

#### B. `phase1b` Recoverable Step-1-Hold ODB & `.dat` Continuity (`D:\mc3_local\full_run\C48` -> `D:\mc3_local\validation_phase1b\C49..C53`)

| Transition | Donor -> Receiver Elements (`Quads`/`Tris`) | `u2` Donor -> Hold [mm] | `RF2` Donor -> Hold [kN] (`Delta %`) | `E_frac` Donor -> Hold [kN*mm] (`Delta %`) | `E_el` Donor -> Hold [kN*mm] (`Delta %`) | `E_tot` `Delta %` | Step-2 `Delta E_frac` [kN*mm] |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`C48 -> C49`** | `17,101` (`16,748`/`353`) -> `22,850` (`22,358`/`492`) | `0.28940 -> 0.28940` | `2.3118 -> 2.2976` (`-0.613%`) | `0.26196 -> 0.26368` (`+0.656%`) | `0.33452 -> 0.33247` (`-0.613%`) | `-0.056%` | `+0.05740` |
| **`C49 -> C50`** | `22,850` -> `24,751` (`24,246`/`505`) | `0.29999 -> 0.30000` | `1.6195 -> 1.5797` (`-2.455%`) | `0.32108 -> 0.32708` (`+1.867%`) | `0.24291 -> 0.23696` (`-2.449%`) | `+0.008%` | `+0.02899` |
| **`C50 -> C51`** | `24,751` -> `25,815` (`25,316`/`499`) | `0.31011 -> 0.31010` | `1.2540 -> 1.2329` (`-1.677%`) | `0.35607 -> 0.35951` (`+0.965%`) | `0.19444 -> 0.19117` (`-1.680%`) | `+0.031%` | `+0.01823` |
| **`C51 -> C52`** | `25,815` -> `26,431` (`25,826`/`605`) | `0.32166 -> 0.32170` | `1.0403 -> 1.0123` (`-2.686%`) | `0.37773 -> 0.38097` (`+0.858%`) | `0.16731 -> 0.16283` (`-2.674%`) | `-0.226%` | `+0.01086` |
| **`C52 -> C53`** *(local-only, outside repo C49..C52 scope)* | `26,431` -> `22,190` (`21,714`/`476`) | `0.34458 -> 0.34460` | `0.7366 -> 1.1872` (**`+61.170%`**) | `0.39184 -> 0.40526` (`+3.426%`) | `0.12691 -> 0.20456` (**`+61.179%`**) | **`+17.555%`** | `+0.01649` |

- **Direct Restart IC Verification (`phase1b` `C48->C53`):** Independent comparison against `D:\mc3_local\validation_phase1b\PK_METHOD_C_CASE3_CYCLE{49..53}.inp` `*INITIAL CONDITIONS, TYPE=SOLUTION` confirms the actual seeded `H` values match `c3_orch.transfer_gp_history` within `%0.7e` rounding precision (`<= 5.00e-6` MPa on quads, `<= 4.92e-7` MPa on tris; `0` discrepancies `> 1e-5` MPa), and diverge from `isoparametric_gp_transfer.py` by up to `67.0334` MPa on tris and `62.1948` MPa on quads (`26-91` tri GPs and `136-294` quad GPs differing `> 1e-4` MPa per transition).
- **`C52 -> C53` Anomaly Diagnosis:** Header inspection of `CYCLE52.inp` vs `CYCLE53.inp` confirms the refined corridor right boundary jumped backward from `x = 64.5` mm (`C52`, `26,431` elements) to `x = 56.0` mm (`C53`, `22,190` elements), un-refining `x in [56.0, 64.5]` mm and causing the `+61.17%` `RF2` and `+61.18%` `E_el` jump. `C53` was already excluded from the repository `phase1b_wake_preserving_validation` `C49..C52` set.

#### C. Local ODB Regenerations (`1425933`, `1426087`, `1425937`) Step-1-Hold & Step-2 Continuity

*(Preserved under their distinct regeneration Job IDs; matching remote production `_PHYS.inp` meshes, frozen UEL `CE8D5EDC...`, `FULL_RUN_SUMMARY.json` reaction/damage metrics, and exact Cycle 4 CSV digits.)*

| Regeneration Job (Matched Prod) | Transition | Donor -> Receiver Elements | `E_frac` Donor -> Hold [kN*mm] (`Delta %`) | `E_el` Donor -> Hold [kN*mm] (`Delta %`) | `E_tot` `Delta %` | Global `max SDV1` Donor -> Hold |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`1425933`** *(Case 1 regen of `1425914`)* | `C0 -> C1` | `2,906 -> 5,417` | `6.1106e-5 -> 6.1224e-5` (`+0.192%`) | `2.2210e-3 -> 2.2016e-3` (`-0.874%`) | `-0.845%` | `0.1517 -> 0.2322` |
| **`1425933`** | `C1 -> C2` | `5,417 -> 5,417` | `2.3467e-4 -> 2.4489e-4` (`+4.357%`) | `2.8109e-3 -> 2.7970e-3` (`-0.496%`) | `-0.122%` | `0.9928 -> 0.9939` |
| **`1425933`** | `C2 -> C3` | `5,417 -> 6,513` | `8.1052e-4 -> 8.3001e-4` (`+2.405%`) | `2.7685e-3 -> 2.7545e-3` (`-0.505%`) | `+0.154%` | `1.0004 -> 1.0031` |
| **`1425933`** | `C3 -> C4` | `6,513 -> 9,721` | `1.8589e-3 -> 1.8676e-3` (`+0.471%`) | `1.8803e-3 -> 1.7991e-3` (`-4.319%`) | `-1.938%` | `1.0015 -> 1.0051` |
| **`1426087`** *(Case 2 regen of `1425915`)* | `C0 -> C1` | `2,906 -> 9,959` | `3.6909e-5 -> 3.9031e-5` (`+5.752%`) | `1.3560e-3 -> 1.3412e-3` (`-1.094%`) | `-0.912%` | `0.1691 -> 0.3050` |
| **`1426087`** | `C1 -> C2` | `9,959 -> 9,959` | `1.0957e-4 -> 1.1385e-4` (`+3.911%`) | `1.8720e-3 -> 1.8673e-3` (`-0.247%`) | `-0.017%` | `0.7292 -> 0.7639` |
| **`1426087`** | `C2 -> C3` | `9,959 -> 9,959` | `4.8143e-4 -> 4.9848e-4` (`+3.541%`) | `2.0022e-3 -> 1.9785e-3` (`-1.185%`) | `-0.269%` | `0.9994 -> 0.9995` |
| **`1426087`** | `C3 -> C4` | `9,959 -> 11,990` | `7.4490e-4 -> 7.5098e-4` (`+0.816%`) | `2.1207e-3 -> 2.1136e-3` (`-0.337%`) | `-0.038%` | `1.0003 -> 1.0003` |
| **`1425937`** *(Case 5 regen of `1425158`)* | `C0 -> C1` | `2,566 -> 15,708` | `6.0782e-5 -> 3.8281e-5` (**`-37.019%`**) | `1.6792e-3 -> 1.7098e-3` (`+1.821%`) | `+0.465%` | `0.1444 -> 0.1166` |
| **`1425937`** | `C1 -> C2` | `15,708 -> 15,708` | `1.2910e-4 -> 1.2978e-4` (`+0.526%`) | `1.9352e-3 -> 1.9344e-3` (`-0.040%`) | `-0.005%` | `0.3039 -> 0.3073` |
| **`1425937`** | `C2 -> C3` | `15,708 -> 15,708` | `1.8908e-4 -> 1.9204e-4` (`+1.564%`) | `2.2462e-3 -> 2.2429e-3` (`-0.147%`) | `-0.014%` | `0.4866 -> 0.5032` |
| **`1425937`** | `C3 -> C4` | `15,708 -> 15,708` | `1.0730e-3 -> 1.0739e-3` (`+0.081%`) | `8.4551e-4 -> 8.4454e-4` (`-0.115%`) | `-0.005%` | `1.0007 -> 1.0007` |

- Note on `1425937` `C0 -> C1`: Across the coarse-to-adaptive step (`2,566 -> 15,708` elements under `transfer_state_fields`), integrated `E_frac` drops by `-37.02%` (`-2.250e-5` kN*mm) and `max SDV1` decreases `0.1444 -> 0.1166` while `E_tot` remains within `+0.465%`; subsequent `C1 -> C4` cycles preserve `E_frac` within `[+0.08%, +1.56%]` and `E_tot` within `<= 0.014%`.

#### D. Measured Costs and Methodological Limitations

- Remote HPC costs: `1425914` Case 1 accepted `1,126s` wall / `882s` CPU (`1,367s` wall / `1,109s` CPU incl. rollback), `1425915` Case 2 accepted `615s` wall / `582s` CPU (`972s` wall / `899s` CPU incl. rollback), `1425158` Case 5 `791.3s` wall / `741.0s` CPU, `1425070` Case 3 `72,944s` solver wall / `72,229s` solver CPU (`79,284s` PBS wall).
- Local read-only audit cost: extracting all ODB energy frames (`phase1b` + `1425937` + `1425933` + `1426087`) and running the Python continuity/operator checks completed locally in `< 120s` total with zero HPC usage.
- Key limitation: original `.odb`s for `1425914`/`1425915`/`1425158` were purged (`MISSING`) with Cycles 0-3 `uel_energy_balance.csv` overwritten (`MISSING`), whereas for `1425070` all 61 `.odb`s (`~17.97 GB`) are `PRESENT_REMOTE_ONLY` (not downloaded; actual Step-1 frame content inside those remote ODBs is `NOT INSPECTED`) while Cycles 0-59 `uel_energy_balance.csv` were overwritten (`MISSING`, only Cycle 60 remains). Consequently, full-field Step-1 displacement equivalence (`U_recv - U_donor_interp`) remains unverified on all four production archives (`MISSING` on `1425914`/`1425915`/`1425158`; `NOT INSPECTED` on `1425070`); `1425933`/`1426087`/`1425937` provide authentic regenerated ODB energy continuity only under their distinct job IDs.

---

## Part 2: Scientific Proposal for Testing the Suspected Triangle GP History Mapping (`c3_orch.transfer_gp_history`)

*(Proposal only: no shared-engine changes, no solver jobs submitted, no invented thresholds or fabricated facts.)*

### 2.1 Operator Lineage and Scope Separation

1. **Affected Family — Case 3 `transfer_gp_history` (`c3_orch`):**
   - Local untracked origin note (`GAP-TRI-01`): `scripts/hpc/benchmark_binned_gp_transfer.py` is `UNTRACKED_LOCAL_ONLY` (absent from committed repository history at `344f5d4f`/`87e183fe`); therefore it is **not** cited as committed provenance. The defect itself is directly verified in the four committed orchestrator copies below:
     - `models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py` (SHA `9DDE7BB8...`; `def transfer_gp_history` L530, L694, L733) — used in **`phase1b` (`C48->C52`)** and local Case 3 runs.
     - `scripts/remeshing/case3_single_job_orchestrator.py` (SHA `9DDE7BB8...`; identical L530, L694, L733).
     - `models/pandey_kumar_mode1/290_method_c_case3_rerun/case3_single_job_orchestrator.py` (SHA `0C9D07C1...`; L531, L695, L734) — used in **`1425369`/`1425778`**.
     - `models/computational_cost_analysis/case3/method_c/case3_single_job_orchestrator.py` (SHA `8B995373...`; L531, L695, L734) — **exact match to remote `1425070`**.
   - **Exact Defects Observed in Source:**
     1. Receiver quad GP inside 1-GP donor triangle (L694/L695): `gp_h = [donor_h_norm.get((best_eid, k), 0.0) for k in range(1, 4)]` queries missing keys `(eid, 2)` and `(eid, 3)` returning `0.0`, dividing donor triangle `H_1` by `3`.
     2. Receiver triangle GP inside 4-GP donor quad or 1-GP donor tri (L733/L734): `gp_range = range(1, 5) if len(dconn) == 4 else range(1, 4)` takes an unweighted 4-GP mean inside donor quads instead of bilinear `M_k(xi, eta)` + `convex_clamp`, and again divides `H_1` by `3` inside donor tris.
     3. Uncontained fallback (L658-681, L715-728): `target_fallback_list` inside `r_quads` still checks `xmin - 1e-5 <= gpx <= xmax + 1e-5` (returning `0.0` outside expanded bboxes), and `r_tris` lacks even an unbounded bbox pass.
2. **Unaffected Family — Case 1, Case 2, and Case 5 Orchestrators (`transfer_state_fields`):**
   - Remote `1425914` (`case1_single_job_orchestrator.py`, SHA `5EE59E77...`, L295), `1425915` (`case2_single_job_orchestrator.py`, SHA `22141D56...`, L293), and `1425158` (`case5_single_job_orchestrator.py`, SHA `C55FC4F6...`, L293) use binned nearest-node and nearest-GP `transfer_state_fields` with `compute_tri_gp_coords` (`gp_idx=1`). They do **not** call `transfer_gp_history` and have no `H1/3` triangle defect.
3. **Unaffected Reference Family — `isoparametric_gp_transfer.py` & Package 171 R12:**
   - `scripts/state_transfer/isoparametric_gp_transfer.py` (SHA `6B421EB1...`) correctly reads 1-GP donor tris via `(best_eid, 1)`/`(best_eid, 0)` without `/3`, evaluates `reconstruct_gp_history(..., limiter_mode=limiter_mode)` at `(best_xi, best_eta)` for receiver tris inside donor quads, and removes bbox clipping on fallback.
   - Package 171 R12 (`scripts/state_transfer/build_package171_r12.py`, SHA `30A6550E...`; `models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/PACKAGE_MANIFEST.json`, SHA `44D7E87C...`) transfers `C5 -> C6` (`12,996 -> 15,252` CPE4 quads, **0 triangles**) from Checkpoint 03 (`converged_checkpoint_03.json`, SHA `EAA122B9...`, Job `1419566`) using `transfer_isoparametric_gp_history`, and is **unaffected** by `c3_orch.transfer_gp_history`.
   - **Candidate Fail-Closed Nuance Identified in Reference Code:** At `isoparametric_gp_transfer.py` L619-624, receiver tris silently return `0.0` if `(best_eid, 1)`/`(best_eid, 0)` is missing or `best_eid is None` (unlike strict quad fail-closed handling). The candidate proposal includes testing fail-closed behavior for missing donor tri keys.

### 2.2 Formal Scientific Proposal Parameters

- **Research Contract Classification:**
  - `goal_id`: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (cross-referenced to open `THESIS_TRANSFER_ENERGY_GAP_CLOSURE_V1` gaps `GAP-TG-03` & `GAP-TG-06`)
  - `method`: `METHOD_C`
  - `operation`: `method_c_triangle_gp_history_test_proposal`
  - `indicator_type`: `F1852_MEASURED_DRIVER`
  - `causal_evidence_status`: `PLANNED` (offline verification & pre-execution design; no solver jobs run under this proposal)
- **Numerical Uncertainty:** Current production Case 3 (`1425070`) and `phase1b` (`C48->C52`) decks experienced `H1/3` attenuation on triangle GPs plus unweighted 4-GP quad-to-tri averaging. In `phase1b` (`C49..C53`), this shifts actual seeded `H` vs `isoparametric_gp_transfer.py` by up to `67.03` MPa (tris) and `62.19` MPa (quads). Quantifying downstream coupled `Step-1-Hold` `RF2`, `E_frac`, and crack trajectory sensitivity requires controlled comparison against unmodified frozen UEL (`CE8D5EDC...`) runs after independent review.
- **Causal Donor Cutoffs and Immutable Reference Hashes:**
  - `phase1b` Donor `C48`: `PK_METHOD_C_CASE3_CYCLE48_state.json` (SHA `D8F51CA38287E4E8FE97B3BC8FEFA758834F3CA862BF78C56DB826224BEB9ABD`), `C48 -> C52` causal step cutoffs (`t_step = 1.0`, `Step-2-Advance` terminal states).
  - Package 171 R12 Donor `CP03`: `converged_checkpoint_03.json` (SHA `EAA122B911FDFC353D230C4BFFCCD60F75D7FAF4A9FBBEC9E5CF6A8B51C0A476`, Job `1419566`).
  - Early Case 3 Audit Series (`JOB1..JOB5`): `results/validation/method_c_transfer_irreversibility_energy_audit_v2.json` (SHA `D14D3C9AF7966DF0AD184A8A090ABFAFA006287FA311C526542183F99B064084`).
- **Frozen Physics:** `f42_mixed_uel.for` (`CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` / `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`) strictly unchanged.
- **Exact Proposed Operator Pair Under Test:**
  - **Baseline Defect Under Investigation:** `c3_orch.transfer_gp_history` (`290_method_c_case3/case3_single_job_orchestrator.py` L530-738 & synced copies).
  - **Candidate Replacement Operator:** Unified invocation of `scripts/state_transfer/isoparametric_gp_transfer.py` (`transfer_isoparametric_gp_history`, augmented optionally with strict fail-closed missing-donor-tri check at L619-624), retaining exact `slit_y`, `slit_a0`, `convex_clamp`, `H >= 0`, and unbounded nearest-element fallback.

### 2.3 Candidate Verification Matrix (Offline Unit & Regression Suite First; Single-Remesh Solver Check Gated on Review)

1. **Stage A — Offline Synthetic Unit Tests (0 HPC cost):**
   - `T1 (Tri -> Quad)`: 1-GP donor triangle (`(eid, 1) = H_0 > 0`) feeding an overlapped receiver quad GP; verify exact recovery `H_0` (`<= 1e-14` MPa), rejecting `H_0 / 3`.
   - `T2 (Quad -> Tri)`: 4-GP bilinear donor quad with linear gradient field `H(x, y) = a + bx + cy` feeding a receiver triangle centroid GP off the centroid; verify exact linear reproduction via `M_k(xi, eta)` + `convex_clamp`, rejecting unweighted mean `(H1+H2+H3+H4)/4`.
   - `T3 (Tri -> Tri)`: Same-mesh and shifted-mesh 1-GP triangle-to-triangle transfer; verify exact `H_1` identity on congruent tris and nearest/contained 1-GP value without `/3`.
   - `T4 (Slit / Crack-Flank Separation)`: Donor & receiver tris/quads straddling `y = slit_y`, `x <= slit_a0`; verify upper-flank receiver GP (`y >= slit_y - 1e-7`) never samples lower-flank donor tri/quad (`y < slit_y`) and vice versa.
   - `T5 (Missing / Out-of-Domain Fail-Closed)`: Missing `(eid, 1)` tri key must raise explicit error rather than silently returning `0.0`; out-of-bbox receiver GP outside donor element bounding boxes (same flank) must map to nearest valid same-flank donor element via unbounded fallback with nonzero fallback counter rather than returning `0.0`.
   - `T6 (Frozen Physics & Bounds)`: `min(H_transferred) >= 0.0`, `H_transferred <= max(H_donor)` per element (`convex_clamp`), zero changes to `f42_mixed_uel.for` hashes.
2. **Stage B — Offline Mixed-Mesh Regression Audit (0 HPC cost):**
   - Replay `phase1b` (`C48 -> C49 -> C50 -> C51 -> C52`) and `JOB3 -> JOB4` checkpoints offline comparing legacy `c3_orch.transfer_gp_history` vs candidate `transfer_isoparametric_gp_history` across all quad & tri GPs: record `max|Delta H|`, `MAE`, tri/quad divergence counts, uncontained/fallback counts, and reconstructed `initial_conditions_solution` fracture/elastic integrals before any solver execution.
   - Verify Package 171 R12 (`build_package171_r12.py`, pure-quad `12,996 -> 15,252`) produces bitwise-identical `initial_conditions_solution.inc` (`22B331F3F55521F06D9F5E25AD653FFA13FDE10287D331375E6CF8A390BDA101`).
   - Verify Case 1/2/5 (`transfer_state_fields`) remain isolated and unaltered (`No shared-engine change` outside explicitly approved scope).
3. **Stage C — Bounded Single-Remesh Solver Sensitivity Check (Deferred until Review Approval):**
   - Only if independent review approves after Stages A-B: run one bounded single-remesh `C48 -> C49` diagnostic comparing unpatched vs patched `transfer_gp_history` Step-1-Hold `RF2`, `E_frac`, `E_el`, `E_tot`, `SDV1` irreversibility, and `uel_energy_balance.csv` against existing descriptive continuity bands and `C48` donor cutoff (`no invented acceptance thresholds`).
4. **Potential Scientific Biases & Confounders:**
   - Restoring `3x` higher history on triangle-mapped GPs (`H_1` vs `H_1/3`) increases initial phase-field crack-driving force near tri transition rings; on mixed meshes with localized damage inside transition tris, this may either improve `Step-1-Hold` force/energy continuity or trigger slightly earlier damage softening relative to historical `1425070` / `phase1b` baselines.
   - Because `1425070` and `phase1b` contain only `~1.9%-2.3%` triangles (`476-605` tris vs `21,714-25,826` quads), transition-ring triangles lie near the corridor boundary where `H` may be small on late cycles, though non-negligible whenever the active tip zone touches transition tris (`up to 67.03 MPa` measured in `phase1b` `C49->C50`, `0.1280 MPa` in `JOB3->JOB4`). Both global integrals and local tri-ring maxima must be inspected separately so small global percentages do not mask local crack-tip attenuation.
