# Autonomous Driver v1 — DRIVER_PATHAHEAD_UPGRADE_V1 (2026-12-19)

**Branch / worktree:** `exp/autonomous-driver-v1` (`D:\Master thesis\autonomous-driver-v1`)  
**Task:** `DRIVER_PATHAHEAD_UPGRADE_V1`  
**Master Goal Status:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` **OPEN** (no `GOAL_COMPLETE`)  
**Coordinator model:** DeepSeek (Command Code coordinator session)  
**Free subagent models:** `free-worker` = `reflection/beam-contributor:free` (completed: harvester per-cycle images); `free-explorer` = `stealth/crux-alpha:free` (completed: package/profile integration report); `free-auditor` = `stealth/glyph-cluster:free` and a second `free-explorer` (`stealth/crux-alpha:free`, code review) were dispatched for independent audit/review but were stopped after >6 min without returning; their scope was verified directly by the coordinator test suite, hashes and gate validation above.

Frozen physics unchanged: EXP_V5_R2 UEL `3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35` (anchor `22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111`); frozen UEL `CE8D5EDC...` untouched; gates/tolerances unchanged (`|RF2 hold jump| <= 5%`, `0` d/H healing, `0` hanging ties, severance `RF2 <= 5%` peak).

## 1. Driver upgrades (`DRIVER_PATHAHEAD_UPGRADE_V1`)

Implemented in `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py` (driver v1.1.0) and `autonomous_driver_abaqus.py`; all 12 requested features are active via `upgrade_schema = DRIVER_PATHAHEAD_UPGRADE_V1` and are fail-closed validated by `validate_case_config`:

| Feature | Implementation |
|---|---|
| **path-ahead guard** | `donor_damage_corridor()` clamps the causal corridor ahead of the front to `max_ahead_mm` and rejects selections beyond it (`PATH_AHEAD_GUARD_VIOLATION`); `evaluate_path_ahead_guard()` rejects cycle tip regression `> max_tip_regression_mm` or jump `> max_tip_jump_mm`; corridor follows evolving damage (no hardcoded y-band/future corridor). |
| **max_d ~ 0.30** | All upgraded configs use `causal_cutoff.rule = max_d_threshold` with `threshold = 0.30` (validated in 0.28..0.32). |
| **rollback half-advance** | Gate breach halves `u2_advance_mm` (`ROLLBACK_ADVANCE_DIVISOR = 2`, `rollback.policy = half_advance`) and `compute_rollback_donor_inc()` steps the donor back to an earlier Step-2 increment `round(inc / 2^h)`. |
| **donor h <= l0/2** | `donor_h_guard_eval()` measures element size `h = sqrt(area)` in the active corridor/process-zone band (max-d tip + `d >= 0.5` nodes, radius `eval_radius_l0_mult * l0`); `build_red_green_receiver()` runs a guarded, iteration-capped refinement loop until `h <= 0.5*l0` (fails closed if unsatisfied). |
| **R2 UEL** | Pinned EXP_V5_R2 (`3DCE168B`) copied and verified before every use; recorded in prepare metadata. |
| **conforming** | Strict Q4+T3 conformity, `0` hanging ties verified for every receiver. |
| **cosine** | Step-2 Advance uses a tabular raised-cosine amplitude `AMP_ADVANCE_COSINE` (`0.5*(1-cos(pi*t))`) applied to `N_RP`; `step2_ramp = cosine` (25 points). |
| **flank-aware** | `pilot._interpolate_nodal_state_nonmatching` on-slit `side_override` retained and recorded (`flank_aware_transfer`). |
| **BC-collar** | `bc_collar_nodes()` selects `N_TOP`/`N_BOTTOM`/`N_PIN` (+ optional radius collar), clamps transferred `d_node = 0` before deck init, writes `N_BC_COLLAR` NSET and fixes phase DOF 3 = 0 in Step-1 and Step-2. Case 3 uses radius 2.0 mm around pin holes. |
| **iteration cap** | Driver-level `cycle.iteration_cap` caps total cycle attempts (`STATUS_STOPPED_ITERATION_CAP`) and refinement loop uses `max_refinement_iterations` / `allowed_max_level` cap with iteration trace. |
| **ZZ** | `pilot.compute_offline_zz_mises_error_proxy` top fraction/count retained (validated > 0) and stats recorded. |
| **1.25x** | Refinement ratio validated exactly 1.25. |

Backward compatibility: old configs without `upgrade_schema` keep previous behavior (legacy refinement path when no corridor block/guard), so existing V1/V2 packages and tests are unaffected.

## 2. Upgraded configurations

- `case1_v3.json` (Case 1 SENP): threshold 0.30, 1.25x red-green 3-iteration h<=l0/2, cosine, collar radius 0, max_cycles 30, iteration_cap 90.
- `case4_v3.json` (Case 4 7-hole): same upgrade set, threshold 0.30, 7-hole clearance/snapback, collar radius 0.
- `case3_v2.json` (Case 3 pin-hole BC): threshold 0.30, pin-hole BCs preserved, BC-collar radius 2.0 mm, 3-hole arc snapback, 1.25x red-green h<=l0/2, cosine, max_cycles 30.

Offline prepare checks (synthetic damage, offline only, not physical):
- Case 1: 3,750–4,660 el, 3 refinement iterations, `h_max = 0.0028–0.0029 <= 0.00375`, conforming, 0 ties, 102 collar nodes clamped, snapshot written.
- Case 4: 4,209 el, 3 iterations, `h_max = 0.0030 <= 0.004`, 7/7 holes untouched, 102 collar nodes.
- Case 3: 6,179 el, 1 iteration, `h_max = 0.106 <= 0.1425`, 3/3 holes untouched, 39 collar nodes (18 clamped).

## 3. Rebuilt packages and profiles

Built with `build_autodrv_pathahead_packages.py` (does not modify existing V1/V2 packages):

| Case | Package dir | Job | Manifest SHA-256 | Bundle SHA-256 | PBS SHA-256 | Command SHA-256 |
|---|---|---|---|---|---|---|
| Case 1 V3 | `P0_case1_singlejob_v3_pathahead_entryq` | `PK_AUTODRV_C1_SINGLEJOB_EQ_V3` | `EC4DFA34…50759` | `CA0A5628…2A3E` | `82E3E6AD…F8A7` | `FE8C87E8…62AA` |
| Case 4 V3 | `P2_case4_singlejob_v3_pathahead_entryq` | `PK_AUTODRV_C4_SINGLEJOB_EQ_V3` | `58B25E8E…18CD` | `A4586893…69F4` | `0BBFEBF5…54FA` | `04AFA5E2…ADBE` |
| Case 3 V2 | `P3_case3_singlejob_v2_pathahead_entryq` | `PK_AUTODRV_C3_SINGLEJOB_EQ_V2` | `373C7467…85EE6` | `86DC116A…6D9B` | `76C2AE9E…4996` | `E1433D82…CA78` |

Profiles registered in `scripts/hpc/autonomous_driver_trust_root.py` and `scripts/hpc/preflight_package49_authorization.py` (`AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V3`, `AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V3`, `AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2`); old profiles preserved. `mode1_execution_gate.validate_manifest` passes offline for all three manifests.

## 4. Per-cycle mesh + damage images in harvest

- Driver writes lightweight `attempts/<attempt_id>/mesh_damage_snapshot.json` (pre-solve in `prepare_cycle_attempt`, post-solve in `run_cycle_attempt`; schema `AUTONOMOUS_DRIVER_MESH_DAMAGE_SNAPSHOT_V1`; excludes all Abaqus binaries).
- Guarded harvester (`harvest_autodrv_run.py`) discovers `attempts/*/mesh_damage_snapshot.json`, renders per-cycle mesh+damage PNGs to `figures/cycle_mesh_damage/cycle_XX_<attempt>_mesh_damage.png` (quads+tris filled by element-average damage with colorbar, tip marker), and records `per_cycle_images` in `harvest_audit.json`.

## 5. Tests

- `test_autonomous_driver_pathahead_upgrade.py`: **7/7 PASS** (config validation, fail-closed mutations, path guard, iteration cap, Case 1/4 guard+cosine+collar+snapshot, rebuilt package/profile parity).
- Fast suites (`test_autonomous_driver_v1.py`, `test_autonomous_driver_abaqus_offline.py`, `test_autonomous_driver_stageb_cases.py`, `test_autonomous_driver_pathahead_upgrade.py`, `test_harvest_autodrv_run.py`, `test_autonomous_driver_case2_v4.py`, `test_autonomous_driver_case2_v5.py`): **46/46 PASS**.
- `test_autonomous_driver_case3_pinhole.py`: **4/4 PASS** (~176 s; full 4,671-element Case 3 prepare).

## 6. Cluster queue status and supersede recommendation

Read-only guarded `qstat -u pr21vyci` at closeout:

- `1430271.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V2`, **old design V2**): **R** in `shortq`, 00:32 elapsed.
- `1430272.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V2`, **old design V2**): **R** in `shortq`, 00:26 elapsed.
- Other-lane jobs untouched (`1430043`, `1430156`, `1430228` running; `1430273` queued).

**No duplicate submission was made.** Recommendation: let the two already-running V2 jobs complete and harvest them (`harvest_autodrv_run.py`), since `qdel` requires explicit authorization and their results are useful evidence. For the **DRIVER_PATHAHEAD_UPGRADE_V1** design, submit the rebuilt **V3 Case 1 / Case 4** packages (and then **Case 3 V2** pin-hole BC package) once a cluster slot is free and V2 has terminated — i.e., treat V3/V2 as the intended superseding design, not a simultaneous duplicate. If V2 finishes and passes severance, record both (V2 as pre-upgrade baseline, V3 as upgraded design) rather than re-submitting V2.

## 7. V3 Case 1 + Case 4 submission (2026-12-19 ~11:58 CET)

- Staged both packages to `/scratchtemp/pr21vyci/runs/mode1_autodrv_c{1,4}_singlejob_v3_pathahead_entryq` (bundle, PBS, job_notifications.sh, manifest) after adding guarded-upload allowlist entries for the V3/V2 scratch dirs in `.agents/scripts/Invoke-GuardedSsh.ps1`.
- `Invoke-Mode1Execution.ps1 -VerifyOnly` PASS for both (`STAGE_B_C1_V3_PREFLIGHT_PROOF_20261219.json`, `STAGE_B_C4_V3_PREFLIGHT_PROOF_20261219.json`).
- Submitted via `Invoke-Mode1Execution.ps1` (technical preflight PASS; once-only accounting):
  - `1430375.mmaster02` — `PK_AUTODRV_C1_SINGLEJOB_EQ_V3` (`RES-M1C3-N2-EC4DFA3403A1-PK_AUTODRV_C1_SINGLEJOB_EQ_V3`, submit proof `STAGE_B_C1_V3_SUBMIT_PREFLIGHT_PROOF_20261219.json`).
  - `1430376.mmaster02` — `PK_AUTODRV_C4_SINGLEJOB_EQ_V3` (`RES-M1C3-N2-58B25E8E9C83-PK_AUTODRV_C4_SINGLEJOB_EQ_V3`, submit proof `STAGE_B_C4_V3_SUBMIT_PREFLIGHT_PROOF_20261219.json`).
- Both observed **R** in `shortq`; old-design `1430271` (Case 1 V2) still **R**; `1430272` (Case 4 V2) harvested (`STOPPED_PHYSICAL_SNAP_EVENT`, 65.29% peak).
- Per-cycle mesh+damage snapshot renderer is wired into `harvest_autodrv_run.py`; terminal harvest of `1430375`/`1430376` will produce `figures/cycle_mesh_damage/cycle_XX_<attempt>_mesh_damage.png` and the terminal bridge handoff will carry the image manifest.

## 8. V3 Case 1 terminal failure and BC-collar fix

- `1430375.mmaster02` terminated `STOPPED_PHYSICAL_SNAP_EVENT` at cycle 1 (wall `00:07:38`, Exit 0; 4/4 attempts SOLVER `NONZERO_EXIT`). Harvested to `autonomous_driver_v1_evidence/case1_real_v3/` (26 files) with **4 per-cycle mesh+damage PNGs** in `figures/cycle_mesh_damage/`.
- Abaqus `.msg` root cause: `A6-FATAL: EXP_V1 operative bound violation ... d_lb_violation=0.137405590` at the first increment. The BC-collar clamp set transferred `d_node=0` at 102 collar nodes but left the obstacle lower bound `d_lb` unchanged (transferred values up to ~0.137).
- Fix in `autonomous_driver_abaqus.py`: clamp `tr_state.d_lb[n]=0.0` together with `d_node[n]=0.0` for every BC-collar node. Added targeted regression test `test_06b_bc_collar_clamps_damage_and_lower_bound_consistently` (damage near top boundary so collar nodes have nonzero transferred damage); upgrade suite **8/8 PASS**.
- Corrected packages built (`build_autodrv_pathahead_v4_packages.py`, old packages preserved): `P0_case1_singlejob_v4_pathahead_entryq`, `P2_case4_singlejob_v4_pathahead_entryq`, `P3_case3_singlejob_v3_pathahead_entryq`; profiles and guarded-upload allowlist updated; not yet submitted (await terminal review/handoff).

## 9. V3 Case 4 terminal failure and harvest

- `1430376.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V3`) terminated F/Exit 0 (`wall 00:26:09`, `cput 00:23:12`, `mem 5,581,512 kb`) with `STOPPED_PHYSICAL_SNAP_EVENT` at cycle 1 (4/4 attempts `NONZERO_EXIT`, same `A6-FATAL: EXP_V1 operative bound violation` from the BC-collar `d_lb` inconsistency fixed in V4). Coarse donor succeeded: `u2=0.00565`, `max_d=0.300068`, Inc 733, `2566 el`, RF2 `0.74828 kN`. Harvested to `autonomous_driver_v1_evidence/case4_real_v3/` (26 files) with 4 per-cycle mesh+damage PNGs.
- Per-cycle mesh+damage images exist for both V3 Case 1 (`case1_real_v3`) and V3 Case 4 (`case4_real_v3`) under `figures/cycle_mesh_damage/`; they are pre-solve transferred mesh+damage snapshots because cycle-1 solver aborted at the first increment.
- Corrected packages with the fixed driver: `P0_case1_singlejob_v4_pathahead_entryq` (`2646B37D…`), `P2_case4_singlejob_v4_pathahead_entryq` (`F7FBFE41…`), `P3_case3_singlejob_v3_pathahead_entryq` (`1BF2F3F6…`); profiles and guarded-upload allowlist updated; tests 8/8 PASS.

## 10. Corrected submissions and Case 3 mediumq 36h (CASE3_DRIVER_MEDIUMQ_V1)

- Corrected submissions after terminal review APPROVE/CONTINUE: `1430381` (C1 V4), `1430382` (C4 V4), `1430383` (C3 V3 pin-hole BC, shortq comparison).
- `CASE3_DRIVER_MEDIUMQ_V1`: built identical Case 3 V3 package at 36h: `P3_case3_singlejob_v3_mediumq36_entryq` (bundle `0D1A2861…` byte-identical to shortq C3 V3; PBS `36:00:00` via `entryq`; manifest `F63242CB…`; contract `AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3_MQ36`). Execution gate now permits AUTODRV walltime up to 36h; trust-root/preflight profiles and upload allowlist updated; tests 8/8 PASS; VerifyOnly PASS; submitted `1430388.mmaster02` (Q mediumq, 36:00:00) in parallel with shortq `1430383`; harvest whichever completes with per-cycle images; future Case 3 submissions mediumq minimum.

## 11. AUTODRV_V4_TERMINAL_FIX_V1 (V4 Case 1 measurement fix -> V5)

- `1430381.mmaster02` (V4 Case 1) terminal F/Exit 0 (`00:19:34`): 0 accepted, 4 rejected with `MEASUREMENT_FAILED:25` after solver Exit0. Harvested to `case1_real_v4` with 4 per-cycle PNGs + composite.
- Root cause: `N_PIN=25` (also `N_BOTTOM` + BC-collar DOF3 fixed) has all DOFs constrained, so Abaqus omits node 25 from `*NODE PRINT N_PHYS` DAT output (24→26); measurement assumed every node present (KeyError 25). Fixed with `_dat_phys_nodal()` defaulting omitted fully constrained nodes to zero displacement/damage in both `measure_attempt` and `load_state_from_outputs`; regression tests PASS (offline 9/9).
- `1430271.mmaster02` (old V2 Case 1) terminal F/Exit 0 (`02:05:07`, `13.38 GB`): harvested to `case1_real_v2`; `STOPPED_PHYSICAL_SNAP_EVENT`, 5 accepted / 8 rejected, final RF2 37.02% peak, max hold jump 4.82%.
- Corrected Case 1 V5 package built/registered/VerifyOnly PASS and submitted as `1430390.mmaster02` (R shortq).
- Monitoring: `1430382` V4 C4 terminal later in turn (F/Exit0 `00:36:07`, 0 accepted/4 rejected `MEASUREMENT_FAILED:114`), harvested to `case4_real_v4` with 4 per-cycle PNGs + composite; corrected Case 4 V5 package `P2_case4_singlejob_v5_pathahead_entryq` (manifest `62DAAAF7…`, bundle `AF3ECE6F…`) built/registered and submitted as `1430392.mmaster02` (R shortq) per validated bridge next operation; `1430383` C3 V3 shortq terminal Exit 137 OOM; `1430388` C3 V3 MQ36 running mediumq; `1430390` C1 V5 running shortq.

## 12. Next

1. Monitor `1430390` (C1 V5), `1430382`, `1430388`; harvest terminal results with per-cycle images; apply same omitted-node fix to future C4/C3 packages (V5/V4) as needed.
2. Keep Master Goal **OPEN**.
