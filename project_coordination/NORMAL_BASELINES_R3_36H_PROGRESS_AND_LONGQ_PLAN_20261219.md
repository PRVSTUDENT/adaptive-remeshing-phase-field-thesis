# Normal R3 36 h benchmarks — progress vs walltime, partial harvest, and 168 h longq resubmission plan

**Date:** 19 December 2026 (16:00–16:10 CET). **Task:** `NORMAL_BASELINES_TERMINAL_HARVEST_V3` follow-up. **Master goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` **OPEN**.

**Models (attribution):** Coordinator and writer = `commandcode-deepseek-v4.1-flash`. Independent read-only verification subagents = `free-auditor` (Glyph Cluster) and `free-explorer` (Crux Alpha) — results folded into the verification record and report.

Machine-readable record: `project_coordination/NORMAL_BASELINES_R3_36H_PROGRESS_AND_LONGQ_PLAN_20261219.json`.

## 1. Progress vs walltime (DIRECTLY_VERIFIED, provisional snapshot)

Sources: `checkpoint_20261219_1045/qstat.json` (10:45 CET), guarded `qstat -xf -F json` at ~15:58 CET, and a partial text harvest at 16:02 CET (`PARTIAL_SNAPSHOT_R_20261219_1600`). The running `.dat`/`.sta` are sampled while written; curves are provisional, not atomic terminal harvests.

Deck Step-2 targets: Case 4 u2 step-1 end 0.00545 → target 0.010105 mm; Case 3 0.045 → 0.345606 mm; Case 2 0.005 → 0.009395 mm. `LPF = (u2 - u2_step1)/(u2_target - u2_step1)`.

| Job | Case | State/Queue | Wall @16:02 | Remaining to 36h PBS / 35:55 watchdog | LPF now (rate/h) | Latest accepted u2 / RF2 | Peak so far | Projected LPF @ watchdog | ETA to LPF=1 @ current rate | Verdict | Watchdog kill (CET) |
|---|---|---|---:|---:|---:|---|---|---:|---:|---|---|
| `1430043.mmaster02` | 4 | `R` / `mediumq` | 29:11:28 | 6:48:32 / 6:43:32 | 0.26254 (0.013816) | 0.006672122 mm / 0.10726258 kN | 0.74059965 kN @ 0.0058325145 mm | 0.35546 (u2≈0.007105 mm) | **53.4 h** | **WILL_HIT_36H_WALL** | 2026-12-19 22:44:47 |
| `1430156.mmaster02` | 3 | `R` / `mediumq` | 28:39:33 | 7:20:27 / 7:15:27 | 0.03284 (0.000866) | 0.054870985 mm / 1.9303782 kN | 4.2319109 kN @ 0.054704788 mm | 0.03912 (u2≈0.05676 mm) | **1116.9 h** | **WILL_HIT_36H_WALL** | 2026-12-19 23:18:04 |
| `1430228.mmaster02` | 2 | `R` / `mediumq` | 20:57:33 | 15:02:27 / 14:57:27 | 0.31802 (0.031334) | 0.0063976935 mm / 0.43845853 kN | 0.54471624 kN @ 0.0051608363 mm | 0.78670 (u2≈0.008458 mm) | **21.8 h** | **WILL_HIT_36H_WALL** | 2026-12-20 06:58:45 |

**Conclusion:** all three will hit the 36 h wall (internal watchdog `--wall-s 129300` = 35 h 55 m) far short of their Step-2 displacement targets. Case 4 load has already softened to 14.5% of its peak at u2 0.006672 mm; Case 3 is at 45.6% of peak; Case 2 at 80.5% of peak. Low/negative reactions do not by themselves establish severance; terminal harvest is still required.

**Caveat — Case 3 RIKS non-monotonicity:** the `.sta` at 10:45 showed LPF 0.0282 while the 06:15 checkpoint recorded 0.0307, i.e. the RIKS arc reversed between those snapshots; it has since risen to 0.03284. Rate-based ETA is therefore approximate, but even the most optimistic reading is far below LPF 1.

**Method A C3 `1430273.mmaster02` (168 h longq):** still `Q` in `longq` at 15:58 CET; estimated start slid from 11:20:45 to **22:51:45 CET** (comment: `Insufficient amount of resource: mem`). `longq` has `resources_max.walltime=168:00:00`, enabled/started; current snapshot shows the queue heavily loaded (`Queued:123 Running:113`). No action taken; do not duplicate or move it.

## 2. Partial harvest completed (DIRECTLY_VERIFIED)

New reusable script `scripts/analysis/normal_baseline_partial_harvest.ps1` (refuses overwrite, requires exact job name, refuses `F` jobs — use terminal harvest then). Snapshots under `models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/partial_case{4,3,2}_14300{43,156,228}_20261219_1600/` (`qstat.json`, `solver.sta`, `solver.dat`, curve stdout/stderr).

| Case | Partial record | States | Latest accepted | DAT SHA-256 | STA SHA-256 |
|---|---|---:|---|---|---|
| 4 | `NORMAL_BASELINES_R3_CASE4_1430043_PARTIAL_20261219_1600.json` | 922 | Step 2 Inc 900: 0.006672122 mm / 0.10726258 kN | `560C8150C867F75D5AB66E86F7C0632DC6AEE8E0E425BEBF2696189A894EFD0F` | `403541E5B3969B2DCB1A1752407F52FDE8B2FCEC664E8B82DECEE6A001F8F636` |
| 3 | `NORMAL_BASELINES_R3_CASE3_1430156_PARTIAL_20261219_1600.json` | 607 | Step 2 Inc 585: 0.054870985 mm / 1.9303782 kN | `BCB3435753FFA8908583F1B2FCC94E34A87C9B42EC694FA74714844BF7ED1C28` | `EFD3ADBAD71F29B481B531C48B69581E752AE58B899D9974845FB3A931AEBBAC` |
| 2 | `NORMAL_BASELINES_R3_CASE2_1430228_PARTIAL_20261219_1600.json` | 4128 | Step 2 Inc 4106: 0.0063976935 mm / 0.43845853 kN | `BE87F2C599CD28BFACF7ADFCFB76FC57F8CAD8491BD1832E77B6394DBDA7078C` | `2218062F106F156EBE09E7D187E2F46858DA30A7A1E059859DE2EF424195AF27` |

Curves: `project_coordination/NORMAL_BASELINES_R3_CASE{4,3,2}_14300{43,156,228}_CURVE_PARTIAL_20261219_1600.csv/.json` with status `PARTIAL_SNAPSHOT_R_20261219_1600`; crack path/damage remains `MISSING` (ODB extraction only after terminal).

## 3. Resubmission / longq plan (CANDIDATE_ONLY — NOT SUBMITTED)

Packages: `models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq/case{4,3,2}/{dc,solve}/`, built by `scripts/analysis/normal_baseline_r3_longq_packages.py`.

- **Byte-identical inputs** to the corresponding `benchmark_36h` packages: `PK_NORMAL_R3_CASE{4,3,2}.inp`, UEL `EXP_V5_R3` (`0F864933...4E4A`), `cb_obstacle_v1.txt/.sha256`, `job_notifications.sh`, `n2_execution_guard.py`. Only job identity, run directory, contract id, manifest purpose and the SOLVE walltime/watchdog changed (168:00:00 PBS walltime, `--wall-s 604500`; DC remains 1 h).
- **New exact contracts** registered branch-locally by `scripts/analysis/normal_baseline_r3_longq_register.py` in `exp_v5_g0_patch_trust_root.py`, `preflight_package49_authorization.py`, `mode1_execution_gate.py`, `.agents/scripts/Invoke-GuardedSsh.ps1`, `Submit-Mode1Batch.ps1`:

| Case | DC contract | SOLVE contract | SOLVE job | SOLVE run dir | SOLVE manifest SHA-256 |
|---|---|---|---|---|---|
| 4 | `NORMAL_BASELINE_R3_CASE4_LONGQ_DC_V1` | `NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1` | `PK_NORM_R3_CASE4_LONGQ_EQ` | `/scratchtemp/pr21vyci/runs/mode1_normal_r3_case4_longq_solve` | `EF907EF62D73CE37DB80E0D3FB7786ACB2D82BF1D562DC2E1ACCA6DBA32D3462` |
| 3 | `NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1` | `NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1` | `PK_NORM_R3_CASE3_LONGQ_EQ` | `/scratchtemp/pr21vyci/runs/mode1_normal_r3_case3_longq_solve` | `77E92875271A68C2F9782BBA6927329DF55A444337F4AE1795CB5CC2562C0088` |
| 2 | `NORMAL_BASELINE_R3_CASE2R2_LONGQ_DC_V1` | `NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1` | `PK_NORM_R3_CASE2R2_LONGQ_EQ` | `/scratchtemp/pr21vyci/runs/mode1_normal_r3_case2r2_longq_solve` | `230C2275644D2E4BD023B230A843E784CE270039E7BA4D3A7F26F76643A29A26` |

DC manifests: Case 4 `10D611AF69F14A66A687F556BAF2014520D052A7550903008CE29E807AF2E3A3`, Case 3 `9273276D28E0720DCD92240E9B886483B3EDBE01321BD0DDE6443764FEBDA6ED`, Case 2 `2348905285119A360DB995FBDA616BC7B9F122F864E042013E9C4A2D28316778`.

- **Exact-scope exceptions:** 168 h walltime allowed only for the three new exact SOLVE contracts (plus the previously registered Method A longq); parallel-execution allowance extended to the six new exact contracts only; all unrelated resources, dependency, receipt and once-only checks unchanged. Guard upload allowlists narrowed to the exact new run directories and filenames.
- **Tests:** `tests/unit/test_normal_baseline_r3_longq.py` (byte identity, manifest gate/trust validation, walltime exactness, unrelated-168h rejection, parallel exactness). Targeted run: 22 passed; full gate + all normal-baseline unit tests: **66 passed**. PS1 AST: 0 errors for guard and submit scripts.
- **Proposed execution sequence (only after independent guarded bridge APPROVE):** for each case, submit one 1 h DC (`entryq -> shortq`) once via `Invoke-Mode1Execution.ps1`; only on authentic `F/Exit 0` and sealed DC receipt, submit one conditional 168 h SOLVE (`entryq -> longq`, 1 CPU / 16 GB, watchdog `--wall-s 604500`) once. Maximum 6 new PBS jobs total (3 DC + 3 SOLVE); no automatic retry; no submission if the corresponding 36 h job is still running or if the plan is not approved.
- **No duplicates:** the running `1430043`, `1430156`, `1430228` are untouched; their terminal harvest and the longq submission are separate stages. New reservations are distinct: `RES-PK_NORM_R3_CASE4_LONGQ_EQ-0001`, `..._CASE3_...`, `..._CASE2R2_...` (and `_DC` variants).

## 4. Harvest readiness for terminal and longq jobs

- `normal_baseline_terminal_harvest.ps1` and `normal_baseline_terminal_odb.ps1` now support `-Longq` (selects `benchmark_longq` manifests; run-dir regex accepts `2r2_longq | 3_longq | 4_longq`). Default 36 h behavior unchanged.
- Terminal harvest commands once `job_state=F`:
  - `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\analysis\normal_baseline_terminal_harvest.ps1 -Case 4 -PbsId 1430043.mmaster02` (then Case 3 / 1430156, Case 2 / 1430228)
  - ODB: `normal_baseline_terminal_odb.ps1 -Case N -PbsId ...`
  - Method A C3 longq: `normal_baseline_method_a_terminal_harvest.ps1 -Case 3 -PbsId 1430273.mmaster02 -Longq` (and ODB script with `-Longq`)
  - Future longq normal benchmark: `normal_baseline_terminal_harvest.ps1 -Case N -PbsId <id> -Longq`.
- Remember: low or negative reactions are consistent with capacity loss but do not alone prove severance; ODB damage topology (`SDV1 >= 0.5`, shared-edge components, boundary contacts) is extracted only from stable terminal ODBs.

## 5. Bridge handoff and next actions

- Guarded bridge handoff request for this estimate, partial harvest and longq plan is recorded in `project_coordination/NORMAL_BASELINES_R3_36H_LONGQ_HANDOFF_20261219.request.txt` (and response when validated). No submission is made until a matching structured APPROVE is received.
- Next: wait for terminal watchdog kills (~22:45, ~23:18 CET 19 Dec; ~06:59 CET 20 Dec), terminal-harvest each case, extract ODB damage, then execute the reviewed longq sequence; monitor `1430273` and harvest once terminal. Master goal **OPEN**.
