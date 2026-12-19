# AUTONOMOUS_DRIVER_V1 — cosine Step-2 amplitude defect and offline fix (19 Dec 2026)

- Branch: `exp/autonomous-driver-v1`
- Discovered while monitoring V5 runs: `1430390.mmaster02` (Case 1 V5), `1430392.mmaster02` (Case 4 V5), `1430388.mmaster02` (Case 3 V3 MQ36)
- Classification: demonstrated numerical defect in `DRIVER_PATHAHEAD_UPGRADE_V1` cycle-deck generation (all three configs)
- No new PBS submitted; Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` **OPEN**

## Defect

`autonomous_driver_abaqus.write_cycle_deck()` added a 25-point cosine `*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR` table starting at `(0.0, 0.0)` and ending at `(1.0, 1.0)`, and applied it to `*BOUNDARY, OP=MOD, AMPLITUDE=AMP_ADVANCE_COSINE` with `N_RP, 2, 2, u2_target`. In Abaqus, amplitude multiplies the total prescribed magnitude. Because the table starts at `0.0`, the prescribed RP displacement at Step-2 start is `0 * u2_target = 0`, not `u2_hold`. Step 2 therefore unloads the specimen from the hold displacement toward zero and reloads along the cosine ramp to `u2_target`.

`compute_rollback_donor_inc()` on a halved retry (`halving_level=1`) selects donor `Step-2` increment `100/2 = 50`. With the defective amplitude that frame is halfway up the reload from zero (`u2 = 0.5 * u2_target`), so the driver then accepted a new "cycle" at a target far below the previous cycle's displacement.

All three upgrade configs carry `step2_ramp: "cosine"` and `cosine_ramp_points: 25`:

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v3.json`
- `results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case4_v3.json`
- `results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_v2.json`

## Direct evidence from running job 1430390 (`cycle04_att01_h0`, `cycle05_att02_h1`)

Generated deck (`attempts/cycle04_att01_h0/AUTOC1_CYCLE04_ATT01_H0.inp`):

```text
*AMPLITUDE, NAME=AMP_ADVANCE_COSINE, DEFINITION=TABULAR
0.0000000000, 0.0000000000
...
0.5000000000, 0.5000000000
...
1.0000000000, 1.0000000000
*BOUNDARY, OP=MOD
N_BC_COLLAR, 3, 3, 0.0
*BOUNDARY, OP=MOD, AMPLITUDE=AMP_ADVANCE_COSINE
N_RP, 2, 2, 0.007496
```

Solver DAT (`AUTOC1_CYCLE04_ATT01_H0.dat`):

- Step-1 hold RP output: `N_RP  U2=7.1960000E-03  RF2=9.1297750E-01` (line 511).
- Step-2 increment 50 RP output: `N_RP  U2=3.7480000E-03  RF2=4.7317610E-01` (line 243298). `3.748e-3 = 0.5 * 7.496e-3` exactly, proving the Step-2 amplitude ramp is from 0 rather than from the hold displacement `7.196e-3`.

Rollback attempt (`full_history.csv` row 7):

- `cycle05_att01_h0`: target `0.007796 mm`, solver `NONZERO_EXIT` (rejected).
- `cycle05_att02_h1`: `halving_level=1`, `donor_cutoff_inc=50`, `u2_start_mm=0.003748`, `target_u2_mm=0.003898`, accepted at `RF2=0.49210891 kN` (`53.8714%` of peak), `max_d_end=0.77948`.
- `cycle06_att01_h0`: target `0.004198 mm`, accepted at `RF2=0.52998287 kN` (`58.0175%` peak). This is below cycles 1–4 displacements (`0.0072–0.0075 mm`), so the accepted trajectory is not monotonically loading.

The legacy hold gate (`rf2_hold_end_jump_pct`) compares Step-1 hold end against the donor state; it does not inspect the Step-1→Step-2 boundary discontinuity or monotonicity of RP displacement, so cycles 1–4 were accepted despite the unload/reload path.

## Impact

- `1430390.mmaster02` (Case 1 V5) has been running the defective amplitude; accepted cycles 1–4 and the cycle-5/6 trajectory cannot be used as monotonic-load physical evidence.
- `1430392.mmaster02` (Case 4 V5) and `1430388.mmaster02` (Case 3 V3 MQ36) share the same configs and driver bundle source; they are currently in coarse donor, so no cycle-level result exists yet, but they will hit the same defect at the first cycle.
- Older V1/V2 configs did not enable `step2_ramp: cosine`. The frozen V5/MQ36 packages remain untouched historical artifacts. No `qdel` or scheduler change was issued (requires explicit authorization).

## Offline fix applied

`results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py` (`write_cycle_deck`, cosine branch):

- First amplitude table value is `hold_frac = u2_hold / u2_target` (clamped to [0,1]); each point is `hold_frac + (1 - hold_frac) * 0.5 * (1 - cos(pi * t_i))`; final value is `1.0`.
- Then `amp(t=0) * u2_target = u2_hold` (continuous Step-1→Step-2 boundary) and `amp(t=1) * u2_target = u2_target`, giving a monotonic cosine ramp from the hold displacement to the advance target.

Regression test updated in `results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_pathahead_upgrade.py` (`_assert_upgraded_prepare`): parses the 25 amplitude pairs, verifies first value equals `u2_hold/u2_target`, first product equals `u2_hold`, midpoint equals `hold_frac + (1-hold_frac)/2`, final value equals 1, and nondecreasing.

## Verification

- `python -m pytest results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_pathahead_upgrade.py -q` → **8 passed**
- `python -m pytest results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_abaqus_offline.py -q` → **9 passed**
- `python -m pytest ... test_autonomous_driver_v1.py test_autonomous_driver_stageb_cases.py test_autonomous_driver_case3_pinhole.py -q` → **23 passed** (236.42 s)
- Total: **40 passed**

## Required next step

Reviewer/user decision required before any new PBS:

1. Preserve affected run evidence; authorize (or decline) scheduler cancellation of 1430390/1430392/1430388; no `qdel` was issued.
2. Build corrected V6 packages from the fixed driver for Cases 1/4/3 with fresh manifests, profiles, preflight only after review; no duplicate submission.
3. Re-run per-cycle images/audit harvesting only after terminal evidence is available.

## Resolution executed after validated review `HND-AUTODRV-V5-COSINE-STEP2-DEFECT-20261219-001`

The validated response returned `APPROVE / CONTINUE` and directed: `qdel affected 1430390/1430392/1430388, harvest evidence, build+submit corrected V6 Cases1/4 shortq and Case3 mediumq36, add monotonic-u2 gate, per-cycle images, bridge handoff`.

- **qdel**: `1430390` and `1430392` were terminated by `qdel` (`qstat -xf` comment "terminated by pr21vyci@mlogin01.cluster"). `1430388` had already finished naturally `F Exit137` at `00:26:10` (`mem 16777216kb` = OOM during coarse donor). Other-lane jobs untouched.
- **Harvest**: guarded `harvest_autodrv_run.py` produced:
  - `case1_real_v5` (1430390): 58 files, 15 per-cycle attempt images plus 2x2 composite `figures/cycle_mesh_damage/NEGATIVE_DEFECT_V5_composite_cycles01_05h1_10_13_mesh_damage.png`; 13 accepted cycles before qdel; history confirms non-monotonic path (`cycle05_att02_h1` target 0.003898 after cycle4 at 0.007496).
  - `case4_real_v5` (1430392): 22 files, 3 per-cycle attempt images; 2 accepted cycles before qdel; all holes untouched.
  - `case3_real_v3_mq36` (1430388): 13 files, 0 per-cycle images, 0 accepted cycles (OOM during coarse donor).
- **Monotonic-u2 gate added**: `autonomous_driver_abaqus._step2_u2_diagnostics` summarizes Step-2 RP U2 diagnostics; `measure_attempt` records `u2_step2_first_mm`, `u2_step2_min_mm`, `u2_step2_drop_mm`, `u2_step2_monotonic`; `evaluate_gate` rejects `STEP2_U2_NON_MONOTONIC`, `STEP2_U2_DROP_*MM`, and `U2_END_*_BELOW_DONOR_*` without changing existing 5% / 0-healing / hole gates. Regression test `test_08_monotonic_u2_gate_and_step2_diagnostics`.
- **Corrected V6 packages built/submitted** (`build_autodrv_v6_packages.py`; old V5/MQ36 dirs preserved):

| Case | Package dir | Manifest SHA-256 | Bundle SHA-256 | PBS SHA-256 | PBS job |
|---|---|---|---|---|---|
| Case 1 V6 shortq | `P0_case1_singlejob_v6_pathahead_entryq` | `5BC9BA6F...` | `C19D1DCB...` | `7C9D7BB1...` | `1430404.mmaster02` R shortq |
| Case 4 V6 shortq | `P2_case4_singlejob_v6_pathahead_entryq` | `D5503E3A...` | `A47C30A2...` | `7A6671AA...` | `1430405.mmaster02` R shortq |
| Case 3 V4 MQ36 | `P3_case3_singlejob_v4_mediumq36_entryq` | `AC2B4E6F...` | `9CB65A47...` | `F85E6AEF...` | `1430406.mmaster02` R mediumq (36h) |

- **Profiles/allowlist**: new trust-root and preflight profiles for the three contracts; `Invoke-GuardedSsh.ps1` guarded-upload allowlist extended for the three V6/V4 MQ36 scratch paths.
- **Preflight proofs**: `STAGE_B_C1_V6_PREFLIGHT_PROOF_20261219.json` and `STAGE_B_C4_V6_PREFLIGHT_PROOF_20261219.json`, `STAGE_C_C3_V4_MQ36_PREFLIGHT_PROOF_20261219.json` (VerifyOnly PASS; datachecks PASS_BOTH), plus distinct submit proofs. All three submitted via `Invoke-Mode1Execution.ps1`; no duplicates; cumulative PBS accounting 184.
- **Tests after gate additions**: `test_autonomous_driver_pathahead_upgrade.py` + `test_autonomous_driver_abaqus_offline.py` + `test_autonomous_driver_v1.py` = **32 PASS** (27.21 s). Broader `test_autonomous_driver_stageb_cases.py` + `test_autonomous_driver_case3_pinhole.py` = **9 PASS** (213.76 s).
- **Status**: V6 runs are active; V5 evidence retained as negative-defect evidence only. Master OPEN.
