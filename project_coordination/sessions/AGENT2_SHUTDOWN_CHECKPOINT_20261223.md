# Agent2 shutdown checkpoint — 23 Dec 2026 (before 22:47 local shutdown)

## Live / overnight jobs (no duplicates)
- **C2 R11 `1431323.mmaster02`** — `PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R11`, mediumq, 64 GB, 36 h, running on `mnode039/0`; **active overnight PK_AUTODRV job**. Owner-directed checkpoint-resume accepted **cycle 8** (`cycle08_att01_h0_r1`), multi-hotspot hole-right refinement guard (c8 right max_d `0.288`; c9 crosses `0.3` with 30 nodes; cycle10 detects/refines right hotspot with 4·l0 disc `R=0.03 mm`, 0.5·l0 guard halo, two gradual rings, per-hotspot path-ahead guard, h≤l0/2). Enhanced sliver repair, saturated_tol 0.02, line_search=false. Cycle9 attempt `cycle09_att01_h1_r8` running. No duplicate C2 job.
- **C3 R3 `1431259.mmaster02`** — **TERMINAL `STOPPED_MAX_CYCLES`**, PBS F Exit0 wall `06:10:10`, accepted 30 cycles; last accepted c30 (`cycle30_att01_h0_r1`) RF2 `1.6048034 kN` = **39.5937% peak**, 28,289 elems, hold `-0.1071%`, healing 0/0; **NOT severed** (threshold `0.202659 kN`). Exited at accepted-cycle cap 30; Muse handoff 004 requests next operation to continue beyond c30.
- **C2 R9 `1431316.mmaster02`** — **COMPLETED_SEVERANCE**, PBS F Exit0 wall `00:16:43`, accepted c17 (`cycle17_att01_h1_r7`, ACCEPTED_DOCUMENTED_SNAP); RF2 `0.0011803 kN` = **0.2168% peak** ≤ 5% threshold (`0.027217 kN`), hold `-21.2633%`, E_EL `-22.3146%`, E_FR `+17.0101%`, healing 0/0, 11,738 elems; solver 910.8 s.
- **C4 R4 `1431301.mmaster02`** — **COMPLETED_SEVERANCE** cycle31 (`cycle31_att01_h1_r3`): RF2 `0.026873496 kN` = **3.7069% peak**, hold `-5.9347%`, E_FR `+0.849%`, healing 0/0, 22,954 elems; peak `0.72496766 kN` (-2.111% Normal / -0.016% MethodA).
- C2 R10 `1431322` failed immediately (6 s, Exit1) `checkpoint config_sha256 mismatch`; driver patched to allow config change with explicit `resume_from_accepted_cycle`; R11 `1431323` running. `1431318` longq belongs to another agent.

## Evidence / GitHub
- C2 R9 severance harvest: `results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R9_SEVERANCE_HARVEST_20261223.json`
- C2 R11/c8 resume evidence: `C2_V21DISC4L0_R10_R11_CYCLE8_RESUME_20261223.json`, config `case2_v19.json`.
- C3 terminal harvest: `C3_V21DISC4L0_R3_TERMINAL_HARVEST_20261223.json`; monitor `C3_C4_V21DISC4L0_R2_MONITOR_20261223.md`; c30 snapshot under `.../case3_real_v21disc4l0_r2/attempts/cycle30_att01_h0_r1/`.
- C4 full-RF video (donor 0–426 from (0,0) + cycles 1–31): `C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_RFu_mesh_damage_20261223.mp4` (sha256 `2f4fd013…35709`).
- C2 full-RF video (donor 0–311 from (0,0) + cycles 1–17): `C2_V21DISC4L0_R9_fullRF_donor_cycles1_17_RFu_mesh_damage_20261223.mp4` (sha256 `fc3313b3…7a9d`).
- Handoffs: 003 APPROVE/CONTINUE (`C2 C4 severed accepted; C3 overnight`); 004 pending C3 max-cycles + C2 R11.

## 1 hr / 1.5 hr checks
- At each mark run `qstat -n -u pr21vyci`; active PK_AUTODRV job is **C2 R11 `1431323`**. Confirm state; if exited, `qstat -x -f`, read `run_summary.json` + `checkpoint.json` + tail `full_history.csv`, diagnose; publish Muse handoff and apply reply; never duplicate a live/reserved job.
- C3 `1431259` already exited with `STOPPED_MAX_CYCLES` (reason preserved).

## Morning resume (no duplicates)
1. `qstat -n -u pr21vyci`; check any C2/PK_AUTODRV live job before submitting anything.
2. Read C2 R11 `checkpoint.json`, `run_summary.json`, tail `full_history.csv`; if `COMPLETED_SEVERANCE` harvest images/audit and publish handoff; if failed/stopped, diagnose and send to Muse before qualified resubmit.
3. Check C3 `1431259` remains terminal `STOPPED_MAX_CYCLES`; only continue if Muse/owner replies with next operation (extend max_cycles/resume cycle30); verify no duplicate C3 job ID before qualified resubmit.
4. `git status`/`git log -1`; pull/verify evidence; no `git reset --hard` or `git add .`.
5. C2 R9 and C4 R4 are complete; do not resubmit them.
