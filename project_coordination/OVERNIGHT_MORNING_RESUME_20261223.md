# Overnight morning resume — Agent2 (2026-12-23)

- Shutdown checkpoint: `project_coordination/sessions/AGENT2_SHUTDOWN_CHECKPOINT_20261223.md`.
- Overnight job to reconcile: C3 R3 `1431259.mmaster02` (`PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64`, mediumq, 64 GB, 36 h, accepted c28 1.5480773 kN = 38.1942% peak, cycle29 running at checkpoint).
- C2 R9 `1431316` COMPLETED_SEVERANCE c17 0.2168% peak; C4 R4 `1431301` COMPLETED_SEVERANCE c31 3.7069% peak — do not resubmit.
- Morning sequence: `qstat -n -u pr21vyci`; `qstat -x -f 1431259.mmaster02`; read C3 `run_summary.json`, `checkpoint.json`, `full_history.csv` tail; if terminal, harvest and send Muse handoff using guarded bridge; verify no duplicate job id before any qualified resubmission.
- 1 hr / 1.5 hr checks: inspect both `PK_AUTODR` jobs; if exited, diagnose from `qstat -x`, `run_summary`, `checkpoint`, `full_history`, then publish Muse handoff and apply reply. Never duplicate a live/reserved job.
