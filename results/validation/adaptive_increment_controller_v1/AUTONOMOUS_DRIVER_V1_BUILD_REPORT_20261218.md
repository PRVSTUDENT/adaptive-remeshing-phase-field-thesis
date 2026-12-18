# Autonomous Method C Driver V1 — Build Report (AUTONOMOUS_DRIVER_BUILD_V1, 2026-12-18)

- **Task / Goal**: `AUTONOMOUS_DRIVER_BUILD_V1` (TASK 2, OFFLINE, 0 PBS until validation approved)
- **Model**: `DeepSeek V4.1 Flash (latest)` high effort — coordinator / sole writer
- **Branch / worktree**: `exp/autonomous-driver-v1` @ `D:\Master thesis\autonomous-driver-v1`, started from
  `exp/method-c-adaptive-increment-controller-v1-r3` HEAD `86d100d4c3cfaffa140b7332b497bca71ae8ddf6`
- **Master goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` — **OPEN** (no `GOAL_COMPLETE`)
- **PBS submissions this task**: `0` (offline build + unit/replay/dry-run tests only; stop for independent review before PBS validation)
- **Frozen invariants preserved**: frozen UEL `CE8D5EDC…ACDD6` untouched; `EXP_V5_R2` UEL
  `3DCE168B…8E35` / anchor `22520AA4…C111` untouched; tolerances unchanged (`±5 %` hold-RF2 gate,
  `healing == 0`, `max 3 halvings`, severance `RF2 ≤ 5 %` of peak); no live `scripts/hpc/*` or gate edits.

## 1. Deliverables

| Artifact | Path |
|---|---|
| Core driver (state machine, gate, rollback, checkpoint, logging, history/cost, replay/mock/dry-run backends, CLI) | `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py` |
| Real Abaqus backend (state loader, adaptive mark/remesh/transfer, EXP_V5_R2 deck + A6 contracts, inline solver/extraction/measurement, bundle manifest) | `results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py` |
| Per-case configs (JSON, pinned physics/tolerances) | `results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case{1,2,3,4}.json` |
| Unit tests (replay/mock/dry-run/resume/rollback/cost/logging/PBS template) | `results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_v1.py` |
| Offline backend tests (contract parity, cutoff, synthetic-state prepare for Cases 1/2/4, synthetic measurement) | `results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_abaqus_offline.py` |
| Evidence manifest (file hashes, test results, replay/dry-run results) | `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/AUTONOMOUS_DRIVER_V1_EVIDENCE_20261218.json` |
| Replay example outputs (Case 2 recorded metrics, incl. rejected attempt + retry + severance) | `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_replay/` |
| Dry-run example outputs (synthetic deterministic backend, clearly non-physical) | `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_dry_run/` |
| Test run logs | `…/autonomous_driver_v1_evidence/AUTONOMOUS_DRIVER_V1_TEST_RUN_NEW_20261218.txt`, `…/AUTONOMOUS_DRIVER_V1_TEST_RUN_FULL_SUITE_20261218.txt` |

## 2. What the driver does

One PBS allocation (1 CPU serial) runs the entire loop with **no agent between cycles**:

1. **Coarse donor** (`phase=init`): copies the configured coarse donor deck + verified `EXP_V5_R2` UEL,
   writes fresh A6 obstacle/auth/exec contracts for a fresh job, runs Abaqus inline (`abaqus job=… input=…
   user=… cpus=1 memory="16 gb" interactive`, no `qsub`), extracts ODB to `odb_extract.json.gz` via
   `abaqus python`, parses `.dat`/`.sta`, selects a **strictly causal** cutoff frame
   (`max_d_threshold` chronological-first crossing, per-case threshold) and loads the committed donor state
   (same field derivation as the recorded builders: DAT `U1/U2/U3`, ODB `SDV2`, mechanics energies,
   discrete RF2, `d_lb = d_node`).
2. **Cycle loop** (per attempt):
   - **mark + remesh**: wrappers around existing modules — configured strategy
     `ratio_cavity_base` (Case 2/1/3: dynamic damage/tip-corridor + `offline_ratio_sweep_2_15_125.
     build_ratio_cavity_mesh`, `1.25^min(cycle, max_power)`) or `red_green_current` (Case 4:
     `pilot.select_driver_marked_eids` + d_elem<0.60 / top-150 ZZ / area filters +
     `conforming_green_refiner.refine_multilevel_red_green_from_base` + `hsm.apply_arc_snapback_on_ref_out`,
     empty mark set → same-mesh continuation);
   - **transfer**: `cgr.transfer_donor_state_to_conforming_mesh` (FIX-13 + GAP-TG-06 + `H:=max(H,POS_M)`),
     strict conformity check (`0` hanging ties, positive Jacobians, expected holes untouched);
   - **deck + contracts**: `sdb.write_3layer_exp_v5_deck` + the recorded `CONST_HOLD` Step-1 Hold /
     monotonic `*STATIC` Step-2 Advance replacement (per-case `step2_num_increments`, `LINE SEARCH=0`,
     `EXTRAPOLATION=NO`); fresh A6 `cb_obstacle_v1` / `cb_attempt_auth_v1` / `cb_exec_mode_v3` (+ `.sha256`);
   - **solve + measure**: inline Abaqus solve → ODB extraction → metrics identical to the recorded
     `measure_c1_cycle` / `measure_c4_cycle` / `compute_c2_r125_cycle_metrics` definitions
     (Hold inc 1 / Hold end / Step-2 end RF2/E_el/E_fr jumps vs donor, min `dd`/`dh` healing counts,
     tip rule per case, hole detection/untouched check);
   - **hold gate**: `|RF2 hold-end jump| <= 5.0 %`, `d_healing_count == 0`, `h_healing_count == 0`,
     expected holes detected & untouched; non-convergence/exit≠0/missing outputs rejected on the same path;
   - **accept**: update peak RF2, accept state as next donor; if `RF2_end <= 5 % × peak` → `COMPLETED_SEVERANCE`;
     if accepted cycles reach `max_cycles` → `STOPPED_MAX_CYCLES`; otherwise advance cycle, reset halving.
   - **reject (ROLLBACK-ON-GATE-BREACH)**: donor unchanged (previous accepted state), preserve rejected attempt
     evidence, halve load advance (`advance = adv/2`, target = donor.u2 + new advance), retry same cycle up to
     `max_halvings = 3`; after the 3rd halving (4th attempt) still breaching → preserve all attempts, stop as
     `STOPPED_PHYSICAL_SNAP_EVENT` for review (never silently accept).
3. **Per-cycle checkpoint/resume**: atomic `checkpoint.json` before each solver call and after each attempt;
   stores phase/status/accepted donor/base donor/peak/halving/attempt index/in-progress spec/log seq.
   `--resume` reloads checkpoint + history; an interrupted in-progress attempt is recorded as an `INTERRUPTED`
   history row (evidence dir preserved), the same attempt spec is re-executed in a fresh `…_rN` attempt dir
   without consuming a halving; terminal status resume is a no-op; config hash/mode mismatch fails closed.
4. **Outputs**: `config_snapshot.json`, `checkpoint.json`, `driver.log.jsonl` (deterministic JSONL with
   monotonic `seq`), `full_history.json` + `full_history.csv` (every coarse/cycle row incl. rejected and
   interrupted attempts, lineage, jump/healing/tip/hole/solver fields), `cost_accounting.json`
   (accepted/rejected/interrupted/coarse solver walltime totals incl. rejected attempts + driver wall),
   `run_summary.json`, `manifest.json` (file hashes).
5. **CLI**: `run --mode {dry-run,replay,real} --config/--case --run-dir [--resume]`,
   `emit-pbs-template` (writes an offline PBS launcher template with dual-channel notification directives and
   `module load gcc/11.4.0 intel/2024.2.0 abaqus/2023 python/gcc/11.4.0/3.11.7`; never submits).
6. **Backends**: `AbaqusBackend` (real, lazy import); `ReplaySolverBackend` (Case 2 recorded per-cycle metrics);
   `MockSolverBackend` (scripted unit-test responses); `DryRunBackend` (deterministic synthetic 3-cycle
   severance exercise, no Abaqus; non-physical).

## 3. Per-case configuration (pinned validation)

`validate_case_config` fails closed unless: schema/case id matched; `E=210 GPa`, `nu=0.3`, `k_res=1e-7`,
`Gc=0.0027` (Case 3 benchmark `0.00228`), `l0 = 0.0075` (C1/C2) / `0.285` (C3) / `0.0080` (C4);
`hold_gate_pct=5.0`; `max_halvings=3`; `severance.rf2_fraction_of_peak=0.05`; expected holes `0/1/3/7`.

| Case | l0 mm | refinement | advance mm | n step-2 incs | coarse donor deck | cutoff rule (recorded target) | status |
|---|---|---|---|---|---|---|---|
| case1 | 0.0075 | ratio_cavity_base 1.25 (max power 1), ahead band | 0.0003 | 60 | `P0_case1_c00_exp5_r2_donor_v7_entryq/.../PK_C1_C00_EXP5R2_DONOR_V7.inp` | max_d ≥ 0.37 (1429623 Inc 288) | configured; validate after Case 2 |
| case2 | 0.0075 | ratio_cavity_base 1.25^min(cycle,3), wake+tip corridor x≤0.635, hole clearance 0.01 | 0.0003 | 60 | `P1_case2_c00_exp5_r2_donor_v4_entryq/.../PK_C2_C00_EXP5R2_DONOR_V4.inp` | max_d ≥ 0.30 (1429595 Inc 190) | primary known-answer validation |
| case3 | 0.285 | ratio_cavity_base 1.25 (provisional) | 0.3625 | 100 | `290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp` | last_frame (pending strategy) | **config only** — pin-hole BC deck parameterization pending; validate LAST |
| case4 | 0.0080 | red_green_current (F1852 marker, d_elem<0.60, top-150 ZZ, area>4e-5, arc snapback) | 0.0004 | 40 | `P2_case4_exp5_r2_seven_hole_v7c_entryq/.../PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp` | max_d ≥ 0.30 (1429962 Inc 733) | configured; parallel with Case 1 after Case 2 |

## 4. Test and offline verification evidence

- **New tests**: `22 passed in 9.84s` (test_autonomous_driver_v1.py + test_autonomous_driver_abaqus_offline.py).
  Covered: config pin/fail-closed validation; gate classification on all 8 recorded Case 2 cycles; full replay
  loop; deterministic logging (two fresh runs byte-identical); max-3-halving rollback + preserved rejected
  attempts; retry-accept + advance reset; non-convergence rollback; checkpoint/resume interrupted attempt and
  terminal no-op; fail-closed changed-config resume; dry-run CLI artifacts + manifest; replay CLI;
  offline PBS template (no qsub); contract byte-parity; obstacle byte-parity; pinned UEL/frozen hashes;
  causal cutoff rules; synthetic-state prepare paths for Cases 1/2/4; synthetic measurement wrapper
  (incl. healing detection).
- **Case 2 replay vs recorded metrics** (`C2_R125_NOLS_CYCLE_METRICS.json`): `COMPLETED_SEVERANCE`,
  7 accepted cycles, 1 rejected attempt. Recorded `C06` (`-12.1389 %` hold RF2, `d_healing_count=1`) is
  classified `REJECTED_GATE_BREACH` (reasons `RF2_HOLD_JUMP_-12.1389PCT_OUTSIDE_PM5PCT;DAMAGE_HEALING_COUNT_1`);
  rollback halves advance `0.0003 → 0.00015 mm` at the unchanged C05C donor (target `0.00685 mm`); the retry is
  accepted and linked `retry_of_attempt_id=cycle06_att01_h0`; final recorded `C08` accepted with
  `RF2 = 0.023199 kN = 3.6259 %` of peak `0.639831 kN < 5 %` → severance. Cost totals reproduce the recorded
  Abaqus walltimes: accepted `2849 s`, rejected `436 s`, total incl. rejected `3285 s`.
- **Dry-run**: `COMPLETED_SEVERANCE` (3 synthetic accepted cycles, peak `0.590013 kN`, final `0.02360052 kN =
  4.0 %`), deterministic artifacts byte-identical across two runs.
- **Offline geometry/contracts**:
  - `build_a6_auth_txt`/`build_a6_exec_txt` byte-identical to the qualified Case 2 C01 solve package;
  - `build_obstacle_text` byte-identical to the qualified Case 2 coarse donor `cb_obstacle_v1.txt`;
  - synthetic-state prepare on authentic coarse meshes produces `0`-tie conforming receivers with expected
    holes untouched: Case 2 (3018 el, 1/1 hole), Case 4 (3275 el, 7/7 holes), Case 1 (2980 el, 0 holes);
  - `bundle_source_manifest` all-present for all four configs (lists every Python source + UEL + coarse deck
    + notification script to stage for the single PBS job).
- **Full existing suite**: 90 passed / 1 failed earlier and 89 passed / 2 failed on a second run — both
  failures are pre-existing/unrelated environment issues in this clean worktree:
  1. `test_exp_v5_r2_candidate.py::test_exp_v5_r2_fortran_minimal_diff_physics_abi_and_gfortran` needs
     `models/pandey_kumar_mode1/155_c5_candidate_mesh/f42_mixed_uel.for`, an untracked fixture present only in
     the original worktree, absent from this fresh worktree;
  2. `test_entryq_reroute_candidate.py::EntryqRerouteCandidateTests::test_08_ps1_ast_syntax_valid` hit a
     transient Windows `OSError: [WinError 6] The handle is invalid` spawning PowerShell (passed in the first
     full run; no live/candidate PS1 file was modified by this build).
  None of the 22 new tests failed in any run.

## 5. Free subagent usage (reported per handoff)

- `free-explorer` (`stealth/crux-alpha:free`): one read-only exploration for the existing cycle-code interface
  map; it ran 17 turns / 45 tool uses and terminated early with an error, returning **no usable final summary**.
  Its work was not relied upon; the coordinator verified all interfaces directly.
- `free-auditor` (`stealth/glyph-cluster:free`): launched read-only independent audit of the new driver,
  tests, hashes, git status and requirement compliance. (Result appended in the handoff/coordination record
  once delivered; coordinator validates any findings before closure.)
- `free-worker` (`reflection/beam-contributor:free`): not used — no disjoint implementation file remained;
  coordinator is sole writer for shared driver/config/test files.

## 6. Honest gaps / limitations (offline build)

1. **Real solver path not executed** (0 PBS): `AbaqusBackend` subprocess solve/extraction and
   `measure_attempt` against authentic Abaqus ODB/DAT are unexercised offline. Deck/contract/obstacle byte
   parity, state loader formulas, adaptive receiver generation, and a synthetic `measure_attempt` fixture
   were verified; authentic end-to-end qualification is the next approved step.
2. **Case 3** is config-only: the current cycle deck writer implements top-displacement Mode-I BCs
   (`N_TOP/N_BOTTOM/N_PIN/N_RP`). Case 3 (pin-hole pull, 65×120 mm, three voids) needs BC/deck
   parameterization and a coarse donor package before real execution; per validation order it is LAST.
3. **Cluster Python environment**: existing cycle modules import `numpy`, `scipy`, `matplotlib` (matplotlib at
   `pilot` import time). The staged bundle manifest covers repo Python files/UEL/deck; the PBS
   `module load python/gcc/11.4.0/3.11.7` environment must provide those packages or the bundle must add them.
4. **Replay hole field**: `C2_R125_NOLS_CYCLE_METRICS.json` does not contain an explicit hole-untouched field;
   replay records `holes_status_source = NOT_PRESENT_IN_RECORDED_METRICS_JSON` and does not fabricate a
   True/False value; the real backend always computes hole detection/untouched on the receiver mesh.
5. **Recorded loop parity**: Case 2 recorded cycles were built by manual per-cycle scripts; the driver uses a
   generalizable adaptive corridor (`max_d`-driven) and `1.25^min(cycle,3)` from base M0, so the single-job
   Case 2 validation is expected to match the recorded **gate/decision/severance behavior and metric magnitude**,
   not necessarily identical element counts per cycle. Any discrepancy will be reported, not tuned silently.

## 7. Post-review PBS validation plan (NOT STARTED — 0 PBS now)

Stop-and-review boundary: **no PBS submission occurs until independent review approves the next stage.**

1. **Case 2 single-job known-answer validation**: stage the source bundle from `bundle_source_manifest`
   + configs + coarse donor deck/UEL + `job_notifications.sh`; emit PBS via `emit-pbs-template` (1 CPU,
   16 GB, dual-channel notifications, `entryq`); run `autonomous_driver_v1.py run --mode real --resume` in
   one allocation (no per-cycle qsub). Acceptance: coarse donor cutoff found; conforming receiver 0 ties;
   hold gate/rollback behaves per protocol; full-history/cost/log/checkpoint artifacts produced; terminal
   state compared quantitatively to recorded Case 2 cycle metrics (including C06-style gate breach handling
   and final severance behaviour). Resume verified by a checkpointed restart test.
2. **Cases 1 + 4 in parallel** single-job runs (independent arrays/jobs), each with its own config/bundle and
   same artifact audit.
3. **Case 3 last**, after parameterizing pin-hole BCs/coarse donor and config review.

No PBS is requested in the build handoff; only review of the offline build, tests, and validation plan.
