# Agent2 shutdown checkpoint — 24 Dec 2026 (shutdown ~00:18)

## Live / queued jobs (no duplicates)
- **C2 R13 `1431329.mmaster02`** — mediumq mnode012/0, **running** cycle16 h1 (`cycle16_att01_h1_r10`, resume accepted c15, stronger 20deg sliver repair, saturated_tol0.05, hole-right guard); c16 had 81 increments completed and was advancing at last check; no failure yet.
- **C2 FRESH `1431333.mmaster02`** — **queued mediumq (Q) backup**: fresh coarse-donor run from cycle0 in new run_dir `/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_fresh_entryq`, config `case2_v22.json`, multi-hotspot enabled from start (4*l0 disc R=0.03mm, 0.5*l0 halo, gradual rings, per-hotspot guard, h<=l0/2), enhanced 20deg repair, saturated_tol0.05, line_search=false; max_cycles40; mediumq 64GB/36h.
- **C3 R4 `1431324.mmaster02`** — mediumq mnode039/0, running; accepted cycle34 (`cycle34_att01_h0_r2`), current cycle35; not severed (checkpoint last read accepted34 current35).
- C2 R12 `1431325` terminal STOPPED_PHYSICAL_SNAP_EVENT c15 documented snap 56.991% peak, c16 h0-h3 SOLVER_FAILED 12,007 elems; C2 R9 `1431316` COMPLETED_SEVERANCE c17 0.2168% peak; C4 R4 `1431301` COMPLETED_SEVERANCE c31 3.7069% peak. `1431318` longq other agent.

## Evidence / Git
- Handoff 005 APPROVE/CONTINUE: "C2 enhanced sliver repair C2 resume c15 severance; monitor C3". Reply committed `6253cfe15`.
- C2 R13 package `C2_V21DISC4L0_R13_PACKAGE_BUILD_20261223.json`, config `case2_v21.json`; handoff 005 and R13 committed `6253cfe15`.
- C2 FRESH package `C2_V21DISC4L0_FRESH_PACKAGE_BUILD_20261223.json`, config `case2_v22.json`, submit log `SUBMIT_C2_V21DISC4L0_FRESH_20261223.log`; job 1431333.
- C3 all-cycle frames 1-33 committed `4e865f2e1`/`5426a718c`; C2 R12 terminal `C2_V21DISC4L0_R12_TERMINAL_HARVEST_20261223.json`.

## Morning resume (no duplicates)
1. `qstat -n -u pr21vyci`; check C3 R4 `1431324`, C2 R13 `1431329`, C2 FRESH `1431333`; no duplicate job IDs.
2. Read each job's run_summary/checkpoint/full_history; if COMPLETED_SEVERANCE harvest + Muse handoff; if terminal failure diagnose and send Muse before qualified resubmit.
3. C2 R12 terminal not severed; R13 c15 fix and FRESH backup are separate jobs; preserve R9 severance. C4 complete.
4. `git status`/`git log -1`; no destructive git actions.
