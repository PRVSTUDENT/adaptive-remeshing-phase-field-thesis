# Agent2 shutdown checkpoint — 23 Dec 2026 (before 22:47 local shutdown)

## Live / overnight jobs (no duplicates)
- **C3 R4 `1431324.mmaster02`** — `PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64`, mediumq, 64 GB, 36 h, running `mnode039/0`; **overnight job** per Muse handoff 004 (`resume cycle30 max_cycles80 mediumq`). Config `case3_v13.json`: resume accepted cycle30, max_cycles 30→80, same donor/multi-hotspot/disc4l0/R=4·l0/gates/healing/hold/snap; cycle31 attempt `cycle31_att01_h1_r2` running. R3 `1431259` stopped at max cycles 30 c30 RF2 1.6048034 kN=39.5937% peak (not severed, hold -0.1071%, healing 0/0).
- **C2 R12 `1431325.mmaster02`** — `PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12`, mediumq, 64 GB, 36 h, running `mnode039/1`; **overnight job**. Config `case2_v20.json`: resume accepted cycle8, multi-hotspot hole-right refinement guard (c8 right max_d 0.288; c9 crosses 0.3 at 30 nodes), 4·l0 disc R=0.03 mm, 0.5·l0 guard halo, gradual rings, per-hotspot path-ahead guard, h≤l0/2; enhanced sliver repair; saturated_tol 0.05 (pins d≥0.95; R11 c9 divergence nodes 5873 d=.9687, 3760 d=.9587); line_search=false.
- C2 R11 `1431323` F Exit0 wall 00:07:11, accepted8, c9 h1/h2/h3 SOLVER_FAILED, terminal `STOPPED_PHYSICAL_SNAP_EVENT`; R12 fixed pin tolerance. C2 R10 `1431322` failed 6 s Exit1 config_sha256 mismatch; driver fixed.
- C2 R9 `1431316` COMPLETED_SEVERANCE c17 (0.0011803 kN =0.2168% peak) and C4 R4 `1431301` COMPLETED_SEVERANCE c31 (3.7069% peak) remain complete; do not resubmit.
- `1431318` longq belongs to another agent.

## Evidence / handoffs
- Handoff 004 `HND-AUTODRV-C2C3-MUSE-20261223-004`: **APPROVE/CONTINUE**; reply “C3 resume cycle30 extend max; C2 R11 overnight”; next instruction “resume C3 cycle30 max_cycles80 mediumq severance video; monitor C2 R11”.
- C3 terminal harvest: `C3_V21DISC4L0_R3_TERMINAL_HARVEST_20261223.json`; C2 R11/R12 evidence: `C2_V21DISC4L0_R10_R11_CYCLE8_RESUME_20261223.json`, `C2_V21DISC4L0_R12_PACKAGE_BUILD_20261223.json`.
- C3 R4 package/build: `C3_V21DISC4L0_R4_PACKAGE_BUILD_20261223.json`; submit log `SUBMIT_C3_V21DISC4L0_R4_20261223.log`; job 1431324.
- C2 R12 submit log `SUBMIT_C2_V21DISC4L0_R12_20261223.log`; job 1431325.
- C2 R9 + C4 full-RF videos already committed (`C2_V21DISC4L0_R9_fullRF_donor_cycles1_17_...mp4`, `C4_V21DISC4L0_R4_fullRF_donor_cycles1_31_...mp4`).

## 1 hr / 1.5 hr checks
- Check `qstat -n -u pr21vyci` for PK_AUTODRV jobs **1431324** (C3 R4) and **1431325** (C2 R12). If either exited: `qstat -x -f`, inspect `run_summary.json`/`checkpoint.json`/tail `full_history.csv`; diagnose exit; publish guarded Muse handoff and apply reply; never duplicate a live/reserved job.
- C3 R3 `1431259` terminal max cycles; C2 R9/C4 done.

## Morning resume (no duplicates)
1. `qstat -n -u pr21vyci`; check any C3/PK_AUTODRV live job before submitting anything.
2. Read C3 R4 and C2 R12 `checkpoint.json`/`run_summary.json`/tail `full_history.csv`; if COMPLETED_SEVERANCE harvest snapshots/audit, build severance full-RF video/handoff; if failed/stopped diagnose and send to Muse before qualified resubmit.
3. Verify no duplicate of `1431324` (C3 R4) or `1431325` (C2 R12) before any action; C2 R9/C4 R4 complete.
4. `git status`/`git log -1`; pull/verify latest evidence; no `git reset --hard` or `git add .`.
